# Task 0007 — Structured LLM extraction, evaluation, and prompt-injection testing

## 1. Request

Add one structured LLM extraction step for the same four supplier fields as the rule-based extractor; verify every evidence quote against stored page text; compare both extractors on labelled fixtures; measure latency/cost; and author 15 hand-written prompt-injection cases. No RAG/agents/frontend/ATIB-100.

## 2. Objective

Produce compatible `extraction_candidates` via `llm_structured_supplier_v1`, with server-side span verification, run metadata, mocked CI tests, and optional live-provider evaluation commands.

## 3. Starting state

- HEAD: `e6b8f89` (docs after Task 0006 `ff51db7`).
- Alembic head: `20261220_0005`.
- Rule extractor: `rule_based_supplier_v1` → candidates + human review.
- Container pytest baseline: 69 passed.
- Working tree: clean.

## 4. Design notes (pre-implementation)

### Existing architecture

- Upload → PyMuPDF pages → rule candidates on `source_extractions` / `source_extraction_pages` / `extraction_candidates`.
- Review: accept → `create_initial_assertion` (new series).

### Proposed LLM workflow

1. Require completed text extraction with pages for the source version.
2. One OpenAI structured-JSON call (no tools).
3. Pydantic-validate field statuses (`extracted`/`missing`/`ambiguous`/`invalid`).
4. Server computes offsets by exact quote match on normalised page text; reject invented spans.
5. Persist `llm_extraction_runs` + LLM `source_extractions` + verified candidates only (`extraction_method=llm_structured_supplier_v1`).

### Provider

- Blueprint: one hosted provider, unspecified vendor → **OpenAI** official SDK, model via `OPENAI_MODEL` (default `gpt-4o-mini`).
- Secrets: `OPENAI_API_KEY`; pricing via `LLM_INPUT_COST_PER_1M_USD` / `LLM_OUTPUT_COST_PER_1M_USD`.
- Tests: mocked provider only.

### Field naming (resolved)

- Extraction schema / PDF label key: `independent_verification`
- Claim predicate stored on candidates/assertions: `bank_reference_independent_verification`
- Mapping is intentional and shared with Task 0006 `PREDICATE_MAP` (alias, not a rename).
- Covered by `test_independent_verification_predicate_alias_matches_rules` and candidate predicate assertions.
- No historical rows or prior migrations rewritten.

## 5. Planned work

1. Alembic `20261220_0006`: widen method CHECK; `llm_extraction_runs`.
2. `afterfact/llm_extraction/*` + API routes.
3. Fixtures, eval script, injection runner.
4. Tests + docs (`LLM_EXTRACTION.md`, `EXTRACTION_EVALUATION.md`).

## 6. Execution log

| Time (IST) | Checkpoint |
|---|---|
| 2026-12-20 ~21:28 | Confirmed clean HEAD `e6b8f89`; created this worklog. |
| 2026-12-20 ~21:55 | Implementation + initial pytest 82 passed; live NOT_RUN. |
| 2026-12-20 ~21:50 | Final verification: naming alias documented/tested; pytest **83 passed**; ruff clean on 0007 paths; compose OK; health live/ready OK; alembic `20261220_0006`. |

## 7. Files created / modified

### Created

- `migrations/versions/20261220_0006_llm_extraction_runs.py`
- `apps/api/afterfact/llm_extraction/`
- `apps/api/afterfact/api/llm_extraction.py`
- `apps/api/tests/test_llm_extraction.py`
- `benchmark/prompt_injection/` (PI-01…15 + README)
- `benchmark/extraction_eval/dataset_v1.json`
- `scripts/run_extraction_eval.py`, `scripts/run_prompt_injection_eval.py`
- `docs/LLM_EXTRACTION.md`, `docs/EXTRACTION_EVALUATION.md`
- this worklog

### Modified

- `apps/api/Dockerfile`, `core/config.py`, `db/models.py`, `main.py`, `ingestion/service.py`, `tests/conftest.py`
- `pyproject.toml`, `.env.example`
- `docs/DECISIONS.md` (DEC-0011), `PROJECT_STATE.md`, `INDEX.md`, `WORKLOG/INDEX.md`

## 8. Final verification

| Check | Result |
|---|---|
| Container pytest | **83 passed** (includes predicate-alias test) |
| Ruff check `apps/api` | clean |
| Ruff format (Task 0007 paths) | clean |
| `docker compose config` | OK |
| Health `/health/live` + `/ready` | OK |
| Alembic current/heads | `20261220_0006 (head)` |
| Live OpenAI evaluation | **NOT_RUN** (`OPENAI_API_KEY` absent) |
| Mock extraction eval | rule exact 0.90; GT-aligned mock LLM 0.975 (labelled mock) |
| Mock PI contracts | 15/15 (not live resistance proof) |
| Secrets in commit | none (`.env` gitignored; `.env.example` placeholders only) |

## 9. Commit

- Message: `feat: add structured LLM extraction and evaluation`
- Hash: `cbae950` (`cbae9509aebd6c18faefff0b8811da4a56c29160`)

## 10. Outstanding limitations

- Live provider eval / live injection resistance not executed.
- Exact future LLM replay not guaranteed.
- Mock GT-aligned scores prove the evaluator, not live model quality.
- Host `psycopg` may remain blocked; use Docker for Alembic/pytest.

## 11. Final status

COMPLETE
