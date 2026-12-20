# AFTERFACT — project state

**Last updated:** 2026-12-20 20:10 IST (Asia/Kolkata)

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
| Phase | R1 — source registry + bitemporal claim schema complete |
| Current release gate | R1 (Week 1–2 foundation / temporal evidence) |
| Overall completion | Runnable API + PG19 + temporal evidence tables/API; no LLM/RAG/decisions yet |

## Progress

### Completed tasks

- Workspace governance (0001).
- Git, FastAPI skeleton, Compose PG19, Alembic baseline, health endpoints (0002).
- Source registry + bitemporal claim schema, as-of queries, supersession service, docs (0003).

### Current task

- None — worklog 0003 complete.

### Next task

- R1 claim ingestion path and/or policy/decision snapshot scaffolding (still no LLM extraction or RAG), or source blob storage + PDF text parse when ready — prefer the next Blueprint Week 1–2 temporal evidence vertical slice without expanding UI.

## Known blockers

- Host-side `psycopg` binary may be blocked by Windows Application Control; prefer container Alembic/pytest for DB work.
- Public README URLs remain placeholders.

## Known technical risks

- Host Postgres ports remapped to `127.0.0.1:15432` (DEC-0004).
- Compose API `DATABASE_URL` must stay on hostname `db` (DEC-0007).
- `transaction_timestamp()` is transaction start, not commit time.
- Six-week scope / 10 Jan 2027 kill criterion.
- Do not fabricate benchmark percentages.

## Latest validation results

| Check | Result |
|---|---|
| Alembic (dev DB) | `20261220_0002 (head)` |
| Tables | `source_documents`, `source_versions`, `claim_assertions`, `claim_assertion_events` |
| `btree_gist` | Installed |
| Triggers | immutable versions/events; controlled assertion recorded close |
| Isolated downgrade/upgrade on `afterfact_test` | `0002→0001→0002` verified |
| Container pytest | **28 passed** |
| Host pytest (`test_health`) | **6 passed** |
| `ruff check` / `ruff format --check` | Passed |
| `/health/live` / `/health/ready` | 200 / ready |

## Latest Git commit

- Verify with `git log -1` (task 0003 changes may be uncommitted until requested).
