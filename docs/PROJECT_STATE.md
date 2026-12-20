# AFTERFACT — project state

**Last updated:** 2026-12-20 20:55 IST (Asia/Kolkata)

## Identity

| Field | Value |
|---|---|
| Project name | AFTERFACT |
| Version | 1.1 |
| Primary specification | `AFTERFACT_Blueprint_v1.1.md` |
| Build window | 21 December 2026 – 31 January 2027 |

## Current phase

| Field | Value |
|---|---|
| Phase | R2 — source ingestion + rule-based extraction complete |
| Current release gate | R2 |
| Overall completion | Temporal evidence, policies/decisions, impact analysis, PDF ingest/rule candidates; no LLM/RAG/frontend |

## Progress

### Completed tasks

- 0001 governance
- 0002 foundation
- 0003 bitemporal evidence + source registry (**commit `06811a1`**)
- 0004 policy versioning + decision snapshots (**commit `9156e24`**)
- 0005 dependency-aware change impact (**commit `3af79d1`**)
- 0006 source ingestion + rule-based extraction (final verification: 69 passed; commit this session)

### Current task

- None — worklog 0006 complete.

### Next task (recommended 0007)

- LLM structured extraction step + validation against rule-based candidates, **or** three-screen UI shell — still no RAG/benchmark unless scoped.

## Known blockers

- Host `psycopg` may be blocked by Windows Application Control; use container Alembic/pytest.
- Public README URLs remain placeholders.

## Known technical risks

- Host DB port `15432`; Compose API URL must use `db` (DEC-0004/0007).
- Blob/DB crash window may leave orphan files under `/data/sources`.
- `transaction_timestamp()` ≠ commit time.
- Only `bank_change_v1` is replay-supported.
- Six-week / 10 Jan 2027 kill criterion.

## Latest validation results

| Check | Result |
|---|---|
| Task 0005 commit | `3af79d1` |
| Alembic | `20261220_0005 (head)` |
| Container pytest | **69 passed** |
| Ruff check | clean |
| Ruff format (Task 0006 paths) | clean |
| Health live/ready | OK |
| PDF library | PyMuPDF `1.25.5` |
| Max upload | 15 MiB / 100 pages |

## Latest Git commit

- `3af79d1` — feat: add dependency-aware change impact analysis  
- Task 0006 commit hash recorded in worklog after this verification commit.
