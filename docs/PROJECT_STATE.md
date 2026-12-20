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
| Phase | R1 foundation — backend environment ready |
| Current release gate | R1 (Week 1: foundation) |
| Overall completion | Governance + runnable FastAPI/PostgreSQL foundation; no domain features yet |

## Progress

### Completed tasks

- Workspace audit and documentation governance (worklog 0001).
- Git initialised on `main`; `.gitignore` added.
- FastAPI application skeleton with typed settings, SQLAlchemy session, `/health/live`, `/health/ready`.
- Docker Compose with PostgreSQL 19 + pgvector image; API service; named volume at `/var/lib/postgresql`.
- Alembic baseline migration `20261220_0001` applied successfully (via API container).
- pytest (6 passed) and ruff check/format recorded.
- `docs/development-setup.md` written.

### Current task

- None — worklog 0002 complete pending final commit documentation.

### Next task

- R1 temporal evidence foundation: source registry tables/migrations, immutable source versions, SHA-256 storage keys, and claim-assertion / claim-event schema (still no LLM extraction or RAG).

## Known blockers

- Host-side `psycopg` binary blocked by Windows Application Control when running Alembic on the host; use `docker compose exec api alembic …` instead.
- Public README clone/demo URLs remain placeholders.

## Known technical risks

- Host ports 5432/5433 occupied on this machine; Compose publishes Postgres on `127.0.0.1:15432` (DEC-0004).
- PostgreSQL recorded-time history remains application-managed.
- Exact LLM response replay is not guaranteed.
- Six-week scope pressure / 10 Jan 2027 kill criterion.
- Benchmark X%/Y% placeholders must not be fabricated.

## Latest validation results

| Check | Result |
|---|---|
| `pytest` | 6 passed (1 Starlette/httpx deprecation warning) |
| `ruff check .` | All checks passed |
| `ruff format --check .` | 22 files already formatted |
| `docker compose config` | Valid |
| `GET /health/live` | HTTP 200 `{"status":"ok"}` |
| `GET /health/ready` | HTTP 200 `{"status":"ready"}` |
| DB image | `pgvector/pgvector:1.0.0-pg19-trixie` → PostgreSQL 19.0; vector extension available 1.0.0 (not installed/used) |
| Alembic | `20261220_0001 (head)` present in `alembic_version` |

## Latest Git commit

- `97ba839` (HEAD) — Record initial commit hash in project state and worklog 0002.
- Parent foundation commit: `2e2d7bc` — Initialise AFTERFACT R1 foundation: Git, FastAPI, PostgreSQL 19, Alembic.
