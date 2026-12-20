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
| Phase | R1 — policies + immutable decision snapshots complete |
| Current release gate | R1 |
| Overall completion | Temporal evidence + policy/decision persistence; no LLM/RAG/impact UI yet |

## Progress

### Completed tasks

- 0001 governance
- 0002 foundation (commit `2e2d7bc` lineage)
- 0003 bitemporal evidence + source registry (**commit `06811a1`**)
- 0004 policy versioning + decision snapshots (verified; commit pending unless requested)

### Current task

- None — worklog 0004 complete pending optional commit.

### Next task (recommended 0005)

- Dependency graph + change-impact analysis / impact inbox backend, **or** source blob storage + PDF text parse — still no LLM/RAG/frontend unless scoped.

## Known blockers

- Host `psycopg` may be blocked by Windows Application Control; use container Alembic/pytest.
- Public README URLs remain placeholders.

## Known technical risks

- Host DB port `15432`; Compose API URL must use `db` (DEC-0004/0007).
- `transaction_timestamp()` ≠ commit time.
- Only `bank_change_v1` is replay-supported.
- Six-week / 10 Jan 2027 kill criterion.

## Latest validation results

| Check | Result |
|---|---|
| Task 0003 commit | `06811a1` |
| Alembic | `20261220_0003 (head)` |
| Container pytest | **41 passed** |
| Health | live/ready OK |
| Ruff | clean (run at completion) |

## Latest Git commit

- `06811a1` — feat: add bitemporal evidence and source registry  
- Task 0004 working tree may still be uncommitted.
