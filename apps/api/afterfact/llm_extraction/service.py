"""Run structured LLM extraction with evidence verification and persistence."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from afterfact.core.config import Settings, get_settings
from afterfact.db.models import (
    ExtractionCandidate,
    LlmExtractionRun,
    SourceExtraction,
    SourceVersion,
)
from afterfact.ingestion.rules import _parse_effective_at
from afterfact.llm_extraction.constants import (
    FIELD_NAMES,
    LLM_EXTRACTOR_NAME,
    LLM_EXTRACTOR_VERSION,
    OUTPUT_SCHEMA_VERSION,
    PREDICATE_MAP,
    PROMPT_VERSION,
    PROVIDER_NAME,
)
from afterfact.llm_extraction.evidence import pages_from_orm, verify_field_evidence
from afterfact.llm_extraction.provider import (
    LlmProvider,
    MockLlmProvider,
    OpenAILlmProvider,
    ProviderError,
)
from afterfact.llm_extraction.schemas import (
    EvidenceCheckResult,
    FieldStatus,
    LlmExtractionResponse,
    LlmExtractionRunRead,
    LlmSupplierExtraction,
)
from afterfact.temporal.ranges import closed_open_range


class LlmExtractionError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class LlmExtractionNotFoundError(LookupError):
    pass


def _estimate_cost(
    *,
    input_tokens: int | None,
    output_tokens: int | None,
    input_rate: float | None,
    output_rate: float | None,
) -> tuple[Decimal | None, str | None]:
    if input_tokens is None or output_tokens is None:
        return None, "token_usage_unavailable"
    if input_rate is None or output_rate is None:
        return None, "pricing_not_configured"
    cost = (
        Decimal(input_tokens) * Decimal(str(input_rate))
        + Decimal(output_tokens) * Decimal(str(output_rate))
    ) / Decimal("1000000")
    return cost, None


def _build_provider(settings: Settings, override: LlmProvider | None) -> LlmProvider:
    if override is not None:
        return override
    if settings.llm_provider_mode == "mock":
        return MockLlmProvider()
    if not settings.openai_api_key:
        raise LlmExtractionError("missing_api_key", "OPENAI_API_KEY is not configured")
    return OpenAILlmProvider(
        settings.openai_api_key,
        timeout_seconds=settings.llm_timeout_seconds,
    )


def _load_text_extraction(session: Session, version_id: UUID) -> SourceExtraction:
    extraction = session.scalar(
        select(SourceExtraction)
        .where(SourceExtraction.source_version_id == version_id)
        .where(SourceExtraction.extractor_name != LLM_EXTRACTOR_NAME)
        .options(selectinload(SourceExtraction.pages))
        .order_by(SourceExtraction.created_at.desc())
    )
    if extraction is None or not extraction.pages:
        raise LlmExtractionError(
            "text_extraction_required",
            "A completed PDF text extraction with pages is required before LLM extraction",
        )
    if extraction.status == "failed":
        raise LlmExtractionError("text_extraction_failed", "Source text extraction failed")
    return extraction


def _candidate_from_check(
    *,
    check: EvidenceCheckResult,
    source_version_id: UUID,
    llm_extraction_id: UUID,
    run_id: UUID,
    valid_range: Any,
    interval_known: bool,
    supplier_subject: str,
) -> dict[str, Any] | None:
    if check.status != FieldStatus.EXTRACTED or check.verification != "verified":
        return None
    field_name = check.field_name
    predicate = PREDICATE_MAP[field_name]
    value = check.value or ""
    object_value: dict[str, Any] = {"value": value}
    if field_name == "independent_verification":
        object_value["verified"] = value.upper() == "YES"
    if field_name == "effective_at":
        parsed = _parse_effective_at(value)
        if parsed is None:
            return None
        object_value["instant"] = parsed.isoformat()

    # bank/verification candidates require a known effective interval
    if field_name in {"bank_reference", "independent_verification", "effective_at"}:
        if not interval_known:
            return None

    subject = f"supplier:{value}" if field_name == "supplier_id" else supplier_subject
    return {
        "subject_key": subject,
        "predicate": predicate,
        "object_value": object_value,
        "valid_during": valid_range,
        "source_locator": {
            "source_version_id": str(source_version_id),
            "extraction_id": str(llm_extraction_id),
            "page_number": check.page_number,
            "char_start": check.char_start,
            "char_end": check.char_end,
            "matched_text_sha256": check.matched_text_sha256,
            "rule_id": f"{LLM_EXTRACTOR_NAME}:{field_name}",
            "llm_run_id": str(run_id),
            "evidence_verified": True,
            "interval_from_effective_at": interval_known,
        },
        "extraction_method": LLM_EXTRACTOR_NAME,
    }


def run_llm_extraction(
    session: Session,
    version_id: UUID,
    *,
    settings: Settings | None = None,
    provider: LlmProvider | None = None,
) -> LlmExtractionResponse:
    cfg = settings or get_settings()
    version = session.get(SourceVersion, version_id)
    if version is None:
        raise LlmExtractionNotFoundError(str(version_id))

    text_extraction = _load_text_extraction(session, version_id)
    total_chars = int(text_extraction.total_character_count)
    if total_chars > cfg.llm_max_input_chars:
        raise LlmExtractionError(
            "document_too_large_for_llm",
            f"Document text ({total_chars} chars) exceeds LLM_MAX_INPUT_CHARS "
            f"({cfg.llm_max_input_chars})",
        )

    pages_orm = sorted(text_extraction.pages, key=lambda item: item.page_number)
    page_tuples = [(p.page_number, p.page_text) for p in pages_orm]
    pages_by_number = pages_from_orm(pages_orm)

    run_id = uuid4()
    started_at = datetime.now(UTC)
    llm_provider = _build_provider(cfg, provider)

    try:
        result = llm_provider.extract(page_tuples, model=cfg.openai_model)
    except ProviderError as exc:
        completed_at = datetime.now(UTC)
        latency = (completed_at - started_at).total_seconds() * 1000.0
        run = LlmExtractionRun(
            id=run_id,
            source_version_id=version_id,
            source_extraction_id=text_extraction.id,
            llm_extraction_id=None,
            provider=PROVIDER_NAME,
            model_name=cfg.openai_model,
            prompt_version=PROMPT_VERSION,
            output_schema_version=OUTPUT_SCHEMA_VERSION,
            status="failed",
            started_at=started_at,
            completed_at=completed_at,
            latency_ms=latency,
            input_tokens=None,
            output_tokens=None,
            total_tokens=None,
            estimated_cost_usd=None,
            error_code=exc.code,
            field_results={},
            metadata_={"failure": exc.message},
        )
        session.add(run)
        session.commit()
        return LlmExtractionResponse(
            run=_run_read(session, run),
            candidate_count=0,
            evidence_checks=[],
        )

    parsed: LlmSupplierExtraction = result.parsed
    checks: list[EvidenceCheckResult] = []
    for name in FIELD_NAMES:
        field = getattr(parsed, name)
        checks.append(verify_field_evidence(name, field, pages_by_number))

    # Effective interval from verified effective_at only.
    effective_check = next(c for c in checks if c.field_name == "effective_at")
    effective_at = None
    if (
        effective_check.status == FieldStatus.EXTRACTED
        and effective_check.verification == "verified"
        and effective_check.value
    ):
        effective_at = _parse_effective_at(effective_check.value)

    if effective_at is None:
        valid_range = closed_open_range(datetime(1970, 1, 1, tzinfo=UTC), None)
        interval_known = False
    else:
        valid_range = closed_open_range(effective_at, None)
        interval_known = True

    supplier_check = next(c for c in checks if c.field_name == "supplier_id")
    supplier_subject = (
        f"supplier:{supplier_check.value}"
        if supplier_check.status == FieldStatus.EXTRACTED and supplier_check.value
        else "supplier:unknown"
    )

    llm_extraction_id = uuid4()
    has_invalid = any(c.status == FieldStatus.INVALID or c.verification == "failed" for c in checks)
    status = "succeeded_with_invalid_fields" if has_invalid else "succeeded"

    cost, cost_reason = _estimate_cost(
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
        input_rate=cfg.llm_input_cost_per_1m_usd,
        output_rate=cfg.llm_output_cost_per_1m_usd,
    )

    llm_extraction = SourceExtraction(
        id=llm_extraction_id,
        source_version_id=version_id,
        extractor_name=LLM_EXTRACTOR_NAME,
        # Unique per run: same extractor name may be re-run on a version.
        extractor_version=f"{LLM_EXTRACTOR_VERSION}+{run_id.hex[:8]}",
        status="succeeded_with_ambiguity" if has_invalid else "succeeded",
        page_count=text_extraction.page_count,
        total_character_count=text_extraction.total_character_count,
        extracted_text_sha256=text_extraction.extracted_text_sha256,
        error_code=None,
        metadata_={
            "prompt_version": PROMPT_VERSION,
            "output_schema_version": OUTPUT_SCHEMA_VERSION,
            "text_extraction_id": str(text_extraction.id),
            "llm_run_id": str(run_id),
        },
    )
    session.add(llm_extraction)
    session.flush()

    candidate_rows: list[ExtractionCandidate] = []
    for check in checks:
        payload = _candidate_from_check(
            check=check,
            source_version_id=version_id,
            llm_extraction_id=llm_extraction_id,
            run_id=run_id,
            valid_range=valid_range,
            interval_known=interval_known,
            supplier_subject=supplier_subject,
        )
        if payload is None:
            continue
        row = ExtractionCandidate(
            id=uuid4(),
            extraction_id=llm_extraction_id,
            subject_key=payload["subject_key"],
            predicate=payload["predicate"],
            object_value=payload["object_value"],
            valid_during=payload["valid_during"],
            source_locator=payload["source_locator"],
            extraction_method=payload["extraction_method"],
        )
        session.add(row)
        candidate_rows.append(row)

    completed_at = datetime.now(UTC)
    run = LlmExtractionRun(
        id=run_id,
        source_version_id=version_id,
        source_extraction_id=text_extraction.id,
        llm_extraction_id=llm_extraction_id,
        provider=PROVIDER_NAME,
        model_name=result.model_name,
        prompt_version=PROMPT_VERSION,
        output_schema_version=OUTPUT_SCHEMA_VERSION,
        status=status,
        started_at=started_at,
        completed_at=completed_at,
        latency_ms=result.latency_ms,
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
        total_tokens=result.total_tokens,
        estimated_cost_usd=cost,
        error_code=None,
        field_results={c.field_name: c.model_dump() for c in checks},
        metadata_={
            "pricing": {
                "input_per_1m_usd": cfg.llm_input_cost_per_1m_usd,
                "output_per_1m_usd": cfg.llm_output_cost_per_1m_usd,
                "cost_null_reason": cost_reason,
            },
            "model_latency_ms": result.latency_ms,
            "wall_completed_at": completed_at.isoformat(),
        },
    )
    session.add(run)
    session.commit()

    return LlmExtractionResponse(
        run=_run_read(session, run, candidate_ids=[row.id for row in candidate_rows]),
        candidate_count=len(candidate_rows),
        evidence_checks=checks,
    )


def get_llm_run(session: Session, run_id: UUID) -> LlmExtractionRunRead:
    run = session.get(LlmExtractionRun, run_id)
    if run is None:
        raise LlmExtractionNotFoundError(str(run_id))
    candidate_ids: list[UUID] = []
    if run.llm_extraction_id is not None:
        candidate_ids = list(
            session.scalars(
                select(ExtractionCandidate.id).where(
                    ExtractionCandidate.extraction_id == run.llm_extraction_id
                )
            )
        )
    return _run_read(session, run, candidate_ids=candidate_ids)


def _run_read(
    session: Session,
    run: LlmExtractionRun,
    candidate_ids: list[UUID] | None = None,
) -> LlmExtractionRunRead:
    _ = session
    return LlmExtractionRunRead(
        id=run.id,
        source_version_id=run.source_version_id,
        source_extraction_id=run.source_extraction_id,
        llm_extraction_id=run.llm_extraction_id,
        provider=run.provider,
        model_name=run.model_name,
        prompt_version=run.prompt_version,
        output_schema_version=run.output_schema_version,
        status=run.status,
        started_at=run.started_at,
        completed_at=run.completed_at,
        latency_ms=run.latency_ms,
        input_tokens=run.input_tokens,
        output_tokens=run.output_tokens,
        total_tokens=run.total_tokens,
        estimated_cost_usd=run.estimated_cost_usd,
        error_code=run.error_code,
        field_results=dict(run.field_results),
        metadata=dict(run.metadata_),
        candidate_ids=candidate_ids or [],
    )
