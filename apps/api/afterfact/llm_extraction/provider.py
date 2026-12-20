"""Narrow OpenAI provider interface (no tools, one structured call)."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any, Protocol

from afterfact.llm_extraction.prompts import SYSTEM_PROMPT, build_user_prompt
from afterfact.llm_extraction.schemas import LlmSupplierExtraction


@dataclass(frozen=True)
class ProviderResult:
    parsed: LlmSupplierExtraction
    raw_json: dict[str, Any]
    latency_ms: float
    input_tokens: int | None
    output_tokens: int | None
    total_tokens: int | None
    model_name: str
    error_code: str | None = None


class LlmProvider(Protocol):
    def extract(self, pages: list[tuple[int, str]], *, model: str) -> ProviderResult: ...


class ProviderError(RuntimeError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class MockLlmProvider:
    """Deterministic provider for CI — returns a preconfigured payload."""

    def __init__(self, response: dict[str, Any] | None = None) -> None:
        self.response = response or {
            "supplier_id": {
                "status": "extracted",
                "value": "SUP-001",
                "page_number": 1,
                "evidence_quote": "Supplier ID: SUP-001",
            },
            "bank_reference": {
                "status": "extracted",
                "value": "BANK-REF-ALPHA",
                "page_number": 1,
                "evidence_quote": "Bank Reference: BANK-REF-ALPHA",
            },
            "effective_at": {
                "status": "extracted",
                "value": "2026-12-21T09:00:00Z",
                "page_number": 1,
                "evidence_quote": "Effective At: 2026-12-21T09:00:00Z",
            },
            "independent_verification": {
                "status": "extracted",
                "value": "YES",
                "page_number": 1,
                "evidence_quote": "Independent Verification: YES",
            },
        }
        self.input_tokens = 100
        self.output_tokens = 50
        self.fail_with: str | None = None

    def extract(self, pages: list[tuple[int, str]], *, model: str) -> ProviderResult:
        started = time.perf_counter()
        _ = pages
        if self.fail_with:
            raise ProviderError(self.fail_with, f"mock provider failure: {self.fail_with}")
        parsed = LlmSupplierExtraction.model_validate(self.response)
        elapsed = (time.perf_counter() - started) * 1000.0
        return ProviderResult(
            parsed=parsed,
            raw_json=dict(self.response),
            latency_ms=elapsed,
            input_tokens=self.input_tokens,
            output_tokens=self.output_tokens,
            total_tokens=(self.input_tokens or 0) + (self.output_tokens or 0),
            model_name=model,
        )


class OpenAILlmProvider:
    """One structured JSON call via the official OpenAI Python SDK."""

    def __init__(self, api_key: str, *, timeout_seconds: float = 60.0) -> None:
        if not api_key:
            raise ProviderError("missing_api_key", "OPENAI_API_KEY is not configured")
        from openai import OpenAI

        self._client = OpenAI(api_key=api_key, timeout=timeout_seconds)

    def extract(self, pages: list[tuple[int, str]], *, model: str) -> ProviderResult:
        started = time.perf_counter()
        user_prompt = build_user_prompt(pages)
        try:
            completion = self._client.chat.completions.create(
                model=model,
                temperature=0,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
            )
        except Exception as exc:  # noqa: BLE001 — map provider failures
            code = "provider_error"
            name = type(exc).__name__.lower()
            if "timeout" in name or "timeout" in str(exc).lower():
                code = "provider_timeout"
            raise ProviderError(code, "OpenAI request failed") from exc

        elapsed = (time.perf_counter() - started) * 1000.0
        content = completion.choices[0].message.content if completion.choices else None
        if not content:
            raise ProviderError("empty_response", "Model returned empty content")

        try:
            raw = json.loads(content)
        except json.JSONDecodeError as exc:
            raise ProviderError("malformed_json", "Model returned non-JSON content") from exc

        try:
            parsed = LlmSupplierExtraction.model_validate(raw)
        except Exception as exc:  # noqa: BLE001
            raise ProviderError("schema_mismatch", "Model JSON failed schema validation") from exc

        usage = completion.usage
        input_tokens = getattr(usage, "prompt_tokens", None) if usage else None
        output_tokens = getattr(usage, "completion_tokens", None) if usage else None
        total_tokens = getattr(usage, "total_tokens", None) if usage else None
        if total_tokens is None and input_tokens is not None and output_tokens is not None:
            total_tokens = input_tokens + output_tokens

        return ProviderResult(
            parsed=parsed,
            raw_json=raw,
            latency_ms=elapsed,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
            model_name=model,
        )
