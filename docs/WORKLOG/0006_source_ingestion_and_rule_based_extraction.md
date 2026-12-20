# Task 0006 — Source ingestion, PDF extraction, and rule-based claim candidates

## 1. Request

Build a secure local document ingestion pipeline: multipart PDF upload, opaque blob storage, PyMuPDF page extraction, deterministic rule-based candidate claims, and human accept/reject before temporal assertion promotion. No LLM/RAG/frontend/benchmark.

## 2. Objective

Accept a synthetic supplier PDF, preserve source identity and page-level provenance, produce rule-based extraction candidates, and promote accepted candidates via the existing claim-assertion service.

## 3. Starting state

- Task 0005 committed: `3af79d1`.
- Alembic head before task: `20261220_0004`.
- Source registry with optional `storage_uri`; no blob store; no PDF parse.
- Container pytest baseline: 56 passed.

## 4. Planned work

Completed as designed: LocalBlobStore, Compose volume, migration `20261220_0005`, upload/extract/review APIs, rule extractor, tests, `docs/SOURCE_INGESTION.md`.

## 5. Execution log

| Time (IST) | Checkpoint |
|---|---|
| 2026-12-20 ~20:40 | Committed Task 0005 (`3af79d1`); created this worklog. |
| 2026-12-20 | Implemented storage, migration, ingestion services, tests, docs. |
| 2026-12-20 | Container: alembic → `20261220_0005`; ruff check clean; **69 passed**. |
| 2026-12-20 ~20:52 | Final verification + git commit (this section). |

## 6. Files created

| Path | Purpose |
|---|---|
| `apps/api/afterfact/storage/*` | LocalBlobStore |
| `apps/api/afterfact/ingestion/*` | PDF + rules + upload/review service |
| `apps/api/afterfact/api/ingestion.py` | Upload / extraction / review routes |
| `migrations/versions/20261220_0005_source_extractions_and_candidates.py` | Schema |
| `apps/api/tests/test_ingestion.py` | Upload/security/rule/review tests |
| `docs/SOURCE_INGESTION.md` | Operator/engineering doc |
| `docs/WORKLOG/0006_*.md` | This worklog |

## 7. Files modified

| Path | Modification |
|---|---|
| `pyproject.toml` | Pin `pymupdf==1.25.5`, `python-multipart` |
| `docker-compose.yml` | `afterfact_source_data` → `/data/sources` |
| `.env.example`, `docs/development-setup.md` | Storage env docs |
| `.gitignore` | Narrowed `storage/` ignore so Python package is tracked |
| `apps/api/afterfact/core/config.py` | `SOURCE_STORAGE_ROOT`, upload limits |
| `apps/api/afterfact/db/models.py`, `db/__init__.py` | Extraction ORM |
| `apps/api/afterfact/main.py` | Mount ingestion router |
| `apps/api/tests/conftest.py` | Truncate + temp storage root |
| `docs/PROJECT_STATE.md`, `DECISIONS.md`, `INDEX.md`, `WORKLOG/INDEX.md` | Status |

## 8. Files deleted or moved

None.

## 9. Commands and tools

```text
docker compose run … ruff format <task-0006 paths>
docker compose run … ruff check apps/api
docker compose run … ruff format --check <task-0006 paths>
docker compose run … pytest -q
curl.exe http://127.0.0.1:8000/health/live
curl.exe http://127.0.0.1:8000/health/ready
docker compose exec api alembic current
```

## 10. Tests and verification (final)

| Check | Result |
|---|---|
| Container pytest | **69 passed** (43.27s) |
| `ruff check apps/api` | All checks passed |
| `ruff format --check` (Task 0006 paths) | 17 files already formatted |
| Docker Compose | `afterfact-api` / `afterfact-db` healthy |
| `/health/live` | `{"status":"ok"}` |
| `/health/ready` | `{"status":"ready"}` HTTP 200 |
| Alembic | `20261220_0005 (head)` |
| Secrets staged | None (`.env` ignored; no uploaded PDFs/blob data) |

## 11. Problems encountered

- Append-only trigger blocked post-insert UPDATE of extraction metadata — fixed by computing rule outcome before INSERT.
- Root `.gitignore` had `storage/` which hid `apps/api/afterfact/storage/` — narrowed to data-root paths.
- Whole-tree `ruff format --check` still flags some already-committed Task 0005 files; Task 0006 paths formatted and checked only (no amend of 0005).

## 12. Outstanding limitations

- Orphan blobs possible on crash between rename and commit (no sweeper/outbox).
- No OCR; scanned/empty-text PDFs rejected.
- Rule extractor covers the synthetic supplier key-value format only.
- LLM extraction comparator not implemented (later task).

## 13. Final result

PDF upload with opaque local storage, PyMuPDF page provenance, deterministic candidates, and human-gated assertion promotion. Final verification green; committed.

## 14. Final status

COMPLETE

## 15. Git commit

| Field | Value |
|---|---|
| Message | `feat: add PDF ingestion and deterministic extraction` |
| Hash | `ff51db7` (`ff51db727812979f60637a6f3515679c64c6ba78`) |
| Parent | `3af79d1` (Task 0005) |

## 16. Next recommended task

Task 0007: one structured LLM extraction step with schema/span validation vs this rule baseline (still no RAG/benchmark unless scoped).
