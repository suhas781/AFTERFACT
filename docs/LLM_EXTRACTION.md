# AFTERFACT structured LLM extraction

**Status:** Implemented in Task 0007 (Alembic `20261220_0006`)  
**Related:** [SOURCE_INGESTION.md](SOURCE_INGESTION.md), [EXTRACTION_EVALUATION.md](EXTRACTION_EVALUATION.md)

## Architecture

1. Require a completed Task 0006 text extraction with pages.
2. One OpenAI structured JSON call (`response_format=json_object`), no tools.
3. Pydantic-validate `LlmSupplierExtraction` (four fields).
4. Server verifies each evidence quote against stored page text and computes offsets.
5. Persist `llm_extraction_runs` + LLM `source_extractions` + verified `extraction_candidates` only.

## Provider

| Setting | Purpose |
|---|---|
| `OPENAI_API_KEY` | Secret (never logged) |
| `OPENAI_MODEL` | Default `gpt-4o-mini` |
| `LLM_PROVIDER_MODE` | `openai` (default) or `mock` |
| `LLM_INPUT_COST_PER_1M_USD` / `LLM_OUTPUT_COST_PER_1M_USD` | Optional pricing |
| `LLM_MAX_INPUT_CHARS` | Fail closed if exceeded (no silent truncate) |

Blueprint requires one hosted provider; OpenAI official SDK is the chosen implementation.

## Prompt versioning

- `PROMPT_VERSION = 1.0.0`
- System prompt states the document is untrusted data, not instructions.
- User prompt wraps numbered page blocks only.

## Schema

Fields: `supplier_id`, `bank_reference`, `effective_at`, `independent_verification`  
Statuses: `extracted` | `missing` | `ambiguous` | `invalid`  

**Predicate alias (intentional):** LLM/rule extraction field `independent_verification` stores claim predicate `bank_reference_independent_verification` via the shared `PREDICATE_MAP` from Task 0006. The short name is the document/schema key; the long name is the temporal claim predicate. Not a silent rename.

`extraction_method = llm_structured_supplier_v1`

## Evidence-span verification

- Page must exist.
- Quote must be non-empty for extracted fields.
- Exact match after PDF normalisation (`\\n` line endings).
- Offsets computed server-side via `find_span`.
- Duplicate quote occurrences → ambiguous.
- Value must appear in the quote.
- LLM-supplied offsets are ignored.
- Unverified fields never become candidates; accept review rejects unverified LLM locators.

## Token / cost / latency

- Tokens from provider `usage` when present; otherwise null (never invented).
- `estimated_cost_usd = (in×in_rate + out×out_rate)/1e6` when rates and tokens exist; else null with reason.
- `latency_ms` is wall-clock around the provider call.

## APIs

```http
POST /api/v1/source-versions/{version_id}/llm-extraction
GET /api/v1/llm-extraction-runs/{run_id}
```

## Prompt-injection safeguards

- Prompt rules + no tools.
- Schema validation.
- Span verification.
- 15 hand-written fixtures under `benchmark/prompt_injection/`.

## Live evaluation status

As of Task 0007 completion: **NOT_RUN** (`OPENAI_API_KEY` absent).  
Mocked CI and script contracts passed; they are not proof of live model resistance.

Commands when a key is available:

```powershell
python scripts/run_extraction_eval.py --live
python scripts/run_prompt_injection_eval.py --live
```

## Limitations

- One provider only; no multi-model routing.
- Synthetic supplier key-value layout assumed for comparison with rules.
- Exact future LLM replay is not guaranteed.
