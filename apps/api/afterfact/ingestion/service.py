"""Upload, extract, and human-review promotion services."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from afterfact.core.config import Settings, get_settings
from afterfact.db.models import (
    ExtractionCandidate,
    ExtractionCandidateReview,
    SourceDocument,
    SourceExtraction,
    SourceExtractionPage,
    SourceVersion,
)
from afterfact.ingestion.pdf import PdfValidationError, extract_pdf_text
from afterfact.ingestion.rules import (
    RULE_EXTRACTOR_NAME,
    RULE_EXTRACTOR_VERSION,
    extract_rule_candidates,
)
from afterfact.ingestion.schemas import (
    CandidateReviewRequest,
    CandidateReviewResponse,
    ExtractionCandidateRead,
    ExtractionPageRead,
    ReviewDecision,
    SourceVersionExtractionRead,
    UploadResponse,
)
from afterfact.storage.local import LocalBlobStore, StorageError
from afterfact.temporal.assertions import AssertionCreate, create_initial_assertion
from afterfact.temporal.ranges import ensure_aware_utc

PDF_MAGIC = b"%PDF-"


class IngestionError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class IngestionNotFoundError(LookupError):
    pass


class IngestionConflictError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def _blob_store(settings: Settings | None = None) -> LocalBlobStore:
    cfg = settings or get_settings()
    return LocalBlobStore(cfg.source_storage_root)


def _validate_upload_bytes(data: bytes, *, max_bytes: int) -> None:
    if not data:
        raise IngestionError("empty_upload", "Uploaded file is empty")
    if len(data) > max_bytes:
        raise IngestionError("file_too_large", f"Upload exceeds {max_bytes} bytes")
    if not data.startswith(PDF_MAGIC):
        raise IngestionError("not_pdf", "Uploaded content is not a PDF (magic bytes)")


def _storage_key_from_uri(storage_uri: str | None) -> str | None:
    if storage_uri is None:
        return None
    if storage_uri.startswith("local:"):
        return storage_uri.removeprefix("local:")
    return storage_uri


def upload_and_extract(
    session: Session,
    source_id: UUID,
    *,
    filename: str | None,
    data: bytes,
    received_at: datetime | None = None,
    settings: Settings | None = None,
) -> UploadResponse:
    """
    Persist PDF bytes, register an immutable source version, extract text, and
    create rule-based candidates. Filename is ignored for filesystem paths.
    """
    cfg = settings or get_settings()
    _ = filename  # never used as a path component
    _validate_upload_bytes(data, max_bytes=cfg.max_upload_bytes)

    document = session.get(SourceDocument, source_id)
    if document is None:
        raise IngestionNotFoundError(str(source_id))

    content_sha256 = hashlib.sha256(data).hexdigest()
    byte_size = len(data)
    received = ensure_aware_utc(received_at or datetime.now(UTC))

    # Lock document while assigning version / checking duplicates.
    locked = session.scalar(
        select(SourceDocument).where(SourceDocument.id == source_id).with_for_update()
    )
    if locked is None:
        raise IngestionNotFoundError(str(source_id))

    existing = session.scalar(
        select(SourceVersion).where(
            SourceVersion.source_document_id == source_id,
            SourceVersion.content_sha256 == content_sha256,
        )
    )
    if existing is not None:
        extraction = session.scalar(
            select(SourceExtraction)
            .where(SourceExtraction.source_version_id == existing.id)
            .order_by(SourceExtraction.created_at.desc())
        )
        if extraction is None:
            raise IngestionConflictError(
                "duplicate_without_extraction",
                "Duplicate content hash exists without extraction metadata",
            )
        candidate_count = session.scalar(
            select(func.count())
            .select_from(ExtractionCandidate)
            .where(ExtractionCandidate.extraction_id == extraction.id)
        )
        return UploadResponse(
            source_id=source_id,
            source_version_id=existing.id,
            version_number=existing.version_number,
            content_sha256=existing.content_sha256,
            media_type=existing.media_type,
            byte_size=existing.byte_size,
            storage_key=_storage_key_from_uri(existing.storage_uri) or "",
            received_at=existing.received_at,
            recorded_at=existing.recorded_at,
            extraction_id=extraction.id,
            extraction_status=extraction.status,
            page_count=extraction.page_count,
            candidate_count=int(candidate_count or 0),
            idempotent_replay=True,
            notes=["duplicate_content_hash_reused_existing_version"],
        )

    next_version = session.scalar(
        select(func.coalesce(func.max(SourceVersion.version_number), 0) + 1).where(
            SourceVersion.source_document_id == source_id
        )
    )
    if next_version is None:
        next_version = 1

    # Validate/extract PDF before persisting permanently when possible.
    try:
        pdf_result = extract_pdf_text(data, max_pages=cfg.max_pdf_pages)
    except PdfValidationError as exc:
        raise IngestionError(exc.code, exc.message) from exc

    store = _blob_store(cfg)
    storage_key: str | None = None
    try:
        storage_key = store.save(data)
        version_id = uuid4()
        extraction_id = uuid4()
        outcome = extract_rule_candidates(
            pdf_result.pages,
            source_version_id=version_id,
            extraction_id=extraction_id,
        )

        version = SourceVersion(
            id=version_id,
            source_document_id=source_id,
            version_number=int(next_version),
            content_sha256=content_sha256,
            media_type="application/pdf",
            byte_size=byte_size,
            storage_uri=f"local:{storage_key}",
            source_issued_at=None,
            received_at=received,
            recorded_at=datetime.now(UTC),
            metadata_={"upload_filename_ignored": True},
        )
        session.add(version)
        session.flush()

        extraction = SourceExtraction(
            id=extraction_id,
            source_version_id=version.id,
            extractor_name=RULE_EXTRACTOR_NAME,
            extractor_version=RULE_EXTRACTOR_VERSION,
            status=outcome.status,
            page_count=pdf_result.page_count,
            total_character_count=pdf_result.total_character_count,
            extracted_text_sha256=pdf_result.extracted_text_sha256,
            error_code=None,
            metadata_=outcome.metadata,
        )
        session.add(extraction)
        session.flush()

        for page in pdf_result.pages:
            session.add(
                SourceExtractionPage(
                    id=uuid4(),
                    extraction_id=extraction.id,
                    page_number=page.page_number,
                    page_text=page.page_text,
                    character_count=page.character_count,
                    page_sha256=page.page_sha256,
                )
            )

        for candidate in outcome.candidates:
            session.add(
                ExtractionCandidate(
                    id=uuid4(),
                    extraction_id=extraction.id,
                    subject_key=candidate["subject_key"],
                    predicate=candidate["predicate"],
                    object_value=candidate["object_value"],
                    valid_during=candidate["valid_during"],
                    source_locator=candidate["source_locator"],
                    extraction_method=candidate["extraction_method"],
                )
            )

        locked.updated_at = datetime.now(UTC)
        session.add(locked)
        session.commit()
    except Exception:
        session.rollback()
        if storage_key is not None:
            try:
                store.delete(storage_key)
            except StorageError:
                pass
        raise

    return UploadResponse(
        source_id=source_id,
        source_version_id=version.id,
        version_number=version.version_number,
        content_sha256=version.content_sha256,
        media_type=version.media_type,
        byte_size=version.byte_size,
        storage_key=storage_key or "",
        received_at=version.received_at,
        recorded_at=version.recorded_at,
        extraction_id=extraction.id,
        extraction_status=extraction.status,
        page_count=extraction.page_count,
        candidate_count=len(outcome.candidates),
        idempotent_replay=False,
        notes=[],
    )


def get_version_extraction(session: Session, version_id: UUID) -> SourceVersionExtractionRead:
    version = session.get(SourceVersion, version_id)
    if version is None:
        raise IngestionNotFoundError(str(version_id))

    extraction = session.scalar(
        select(SourceExtraction)
        .where(SourceExtraction.source_version_id == version_id)
        .options(
            selectinload(SourceExtraction.pages),
            selectinload(SourceExtraction.candidates).selectinload(ExtractionCandidate.review),
        )
        .order_by(SourceExtraction.created_at.desc())
    )
    if extraction is None:
        raise IngestionNotFoundError(f"extraction for version {version_id}")

    pages = sorted(extraction.pages, key=lambda item: item.page_number)
    candidates: list[ExtractionCandidateRead] = []
    for candidate in extraction.candidates:
        review_status = "pending"
        assertion_id = None
        if candidate.review is not None:
            review_status = candidate.review.decision
            assertion_id = candidate.review.assertion_id
        lower = candidate.valid_during.lower if candidate.valid_during is not None else None
        upper = candidate.valid_during.upper if candidate.valid_during is not None else None
        candidates.append(
            ExtractionCandidateRead(
                id=candidate.id,
                subject_key=candidate.subject_key,
                predicate=candidate.predicate,
                object_value=dict(candidate.object_value),
                valid_during_lower=lower,
                valid_during_upper=upper,
                source_locator=dict(candidate.source_locator),
                extraction_method=candidate.extraction_method,
                review_status=review_status,
                assertion_id=assertion_id,
            )
        )

    return SourceVersionExtractionRead(
        source_version_id=version.id,
        version_number=version.version_number,
        content_sha256=version.content_sha256,
        media_type=version.media_type,
        byte_size=version.byte_size,
        storage_key=_storage_key_from_uri(version.storage_uri),
        extraction_id=extraction.id,
        extractor_name=extraction.extractor_name,
        extractor_version=extraction.extractor_version,
        status=extraction.status,
        page_count=extraction.page_count,
        total_character_count=extraction.total_character_count,
        extracted_text_sha256=extraction.extracted_text_sha256,
        error_code=extraction.error_code,
        metadata=dict(extraction.metadata_),
        pages=[
            ExtractionPageRead(
                page_number=page.page_number,
                page_text=page.page_text,
                character_count=page.character_count,
                page_sha256=page.page_sha256,
            )
            for page in pages
        ],
        candidates=candidates,
    )


def review_candidate(
    session: Session,
    candidate_id: UUID,
    payload: CandidateReviewRequest,
) -> CandidateReviewResponse:
    candidate = session.scalar(
        select(ExtractionCandidate)
        .where(ExtractionCandidate.id == candidate_id)
        .options(selectinload(ExtractionCandidate.review))
        .with_for_update()
    )
    if candidate is None:
        raise IngestionNotFoundError(str(candidate_id))
    if candidate.review is not None:
        raise IngestionConflictError(
            "already_reviewed",
            "Candidate already has a final review decision",
        )

    assertion_id: UUID | None = None
    try:
        if payload.decision == ReviewDecision.ACCEPT:
            locator = dict(candidate.source_locator)
            # LLM candidates must carry server-verified evidence; never promote otherwise.
            if candidate.extraction_method == "llm_structured_supplier_v1":
                if locator.get("evidence_verified") is not True:
                    raise IngestionConflictError(
                        "unverified_llm_evidence",
                        "LLM candidate lacks verified evidence and cannot be accepted",
                    )
            # New assertion series; do not auto-supersede existing claims.
            assertion = create_initial_assertion(
                session,
                AssertionCreate(
                    assertion_series_id=uuid4(),
                    version_number=1,
                    source_version_id=UUID(str(locator["source_version_id"])),
                    subject_key=candidate.subject_key,
                    predicate=candidate.predicate,
                    object_value=dict(candidate.object_value),
                    valid_from=candidate.valid_during.lower,
                    valid_to=candidate.valid_during.upper,
                    source_locator=locator,
                    assertion_origin="human",
                    actor_type="human",
                    actor_reference=payload.reviewer_reference,
                    event_payload={
                        "promoted_from_candidate_id": str(candidate.id),
                        "extraction_method": candidate.extraction_method,
                    },
                ),
            )
            assertion_id = assertion.id

        review = ExtractionCandidateReview(
            id=uuid4(),
            candidate_id=candidate.id,
            decision=payload.decision.value,
            reviewer_reference=payload.reviewer_reference,
            assertion_id=assertion_id,
            event_payload={"decision": payload.decision.value},
        )
        session.add(review)
        session.commit()
        session.refresh(review)
    except IntegrityError as exc:
        session.rollback()
        raise IngestionConflictError(
            "review_conflict",
            "Review could not be persisted (duplicate or constraint)",
        ) from exc
    except Exception:
        session.rollback()
        raise

    return CandidateReviewResponse(
        candidate_id=candidate.id,
        decision=payload.decision,
        reviewer_reference=payload.reviewer_reference,
        assertion_id=assertion_id,
        created_at=review.created_at,
    )
