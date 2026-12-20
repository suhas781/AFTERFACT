# AFTERFACT — project state

**Last updated:** 2026-12-20 21:45 IST (Asia/Kolkata)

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
| Phase | R2 — dependency-aware change impact engine (backend) complete |
| Current release gate | R2 (impact analysis) |
| Overall completion | Temporal evidence + policies/decisions + typed impact analysis; no LLM/RAG/frontend |

## Progress

### Completed tasks

- 0001 governance
- 0002 foundation
- 0003 bitemporal evidence + source registry (**commit `06811a1`**)
- 0004 policy versioning + decision snapshots (**commit `9156e24`**)
- 0005 dependency-aware change impact engine (verified; commit pending unless requested)

### Current task

- None — worklog 0005 complete pending optional commit.

### Next task (recommended 0006)

- Source blob storage + PDF text extraction, **or** impact-case inbox / review API polish — still no LLM/RAG/frontend unless scoped.

## Known blockers

- Host `psycopg` may be blocked by Windows Application Control; use container Alembic/pytest.
- Public README URLs remain placeholders.

## Known technical risks

- Host DB port `15432`; Compose API URL must use `db` (DEC-0004/0007).
- `transaction_timestamp()` ≠ commit time.
- Only `bank_change_v1` is replay-supported.
- Impact engine supports only documented evidence/policy paths (not general graph reasoning).
- Six-week / 10 Jan 2027 kill criterion.

## Latest validation results

| Check | Result |
|---|---|
| Task 0004 commit | `9156e24` |
| Alembic | `20261220_0004 (head)` |
| Container pytest | **56 passed** |
| Impact analysis elapsed_ms (sample correction) | **~31 ms** |
| Ruff | clean |

## Latest Git commit

- `9156e24` — feat: add versioned policies and immutable decision snapshots  
- Task 0005 working tree may still be uncommitted.
