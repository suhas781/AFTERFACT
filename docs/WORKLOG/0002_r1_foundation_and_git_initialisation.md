# Task 0002 — R1 foundation and Git initialisation

## 1. Request

Prepare a clean, runnable backend development environment: local Git, FastAPI skeleton, PostgreSQL 19 with pgvector via Docker Compose, SQLAlchemy session management, Alembic baseline, environment configuration, liveness/readiness health endpoints, and basic automated tests. No temporal evidence, decision logic, AI extraction, RAG, graph processing or business functionality.

## 2. Objective

Satisfy the R1 foundation acceptance criteria: Git initialised, backend starts, PostgreSQL 19 starts with correct volume mount, API connects to DB, health endpoints work, Alembic baseline upgrades, tests/lint recorded, documentation updated.

## 3. Starting state

- Docs governance from task 0001 present (`docs/INDEX.md`, `PROJECT_STATE.md`, `DECISIONS.md`, templates).
- `docs/WORKLOG/INDEX.md` and `0001_*.md` were missing at task start; restored from prior record before proceeding.
- No Git repository.
- No Python application, Compose stack, or migrations.
- Host Python: 3.11.0 (`C:\Program Files\Python311\python.exe`). Python 3.12 launcher not available; Python 3.14 blocked by Application Control.
- `uv` not on PATH at task start.
- Docker CLI present but daemon initially stopped.
- Git identity present: `Suhas G S` / `suhasgs834@gmail.com`.

## 4. Planned work

1. Restore worklog index / 0001 if needed; create this worklog as IN_PROGRESS.
2. `git init -b main` and professional `.gitignore`.
3. Install `uv`; create `.venv` with Python 3.12; define `pyproject.toml` and lock dependencies.
4. Implement FastAPI app: config, DB session, `/health/live`, `/health/ready`.
5. Docker Compose (pgvector/pgvector:1.0.0-pg19-trixie), Dockerfile, `.env.example`.
6. Alembic baseline migration (no business tables).
7. pytest + ruff; Docker build/up verification.
8. `docs/development-setup.md`; update PROJECT_STATE, INDEX, DECISIONS, worklog.
9. Initial Git commit.

## 5. Execution log

| Time (IST) | Checkpoint |
|---|---|
| 2026-12-20 ~19:46 | Read PROJECT_STATE, INDEX, DECISIONS, rules; discovered WORKLOG files missing. |
| 2026-12-20 ~19:47 | Restored WORKLOG INDEX + 0001; created 0002 as IN_PROGRESS. |
| 2026-12-20 ~19:47 | Installed `uv` 0.14.0; installed CPython 3.12.16 via uv. |
| 2026-12-20 ~19:48 | `git init -b main`; wrote `.gitignore`. |
| 2026-12-20 ~19:50 | Created pyproject, FastAPI package, health routes, tests, Compose, Dockerfile, Alembic baseline. |
| 2026-12-20 ~19:51 | Created `.venv` and installed project with `uv pip install -e ".[dev]"`. |
| 2026-12-20 ~19:52 | pytest: 6 passed. |
| 2026-12-20 ~19:53 | ruff check passed; format fixed one test file; `docker compose config` valid. |
| 2026-12-20 ~19:53 | Docker daemon was down; started Docker Desktop; waited until ready. |
| 2026-12-20 ~19:56 | Image build succeeded; host port 5432 bind failed; 5433 occupied by Metabase Postgres. |
| 2026-12-20 ~19:57 | Remapped host publish to `127.0.0.1:15432`; stack healthy. |
| 2026-12-20 ~19:58 | Verified live/ready HTTP 200; PostgreSQL 19.0; vector extension available 1.0.0 (not installed). |
| 2026-12-20 ~19:59 | Host Alembic blocked by Application Control on psycopg DLL; container Alembic upgrade → `20261220_0001`. |
| 2026-12-20 ~20:05 | Wrote `docs/development-setup.md`; updated INDEX/PROJECT_STATE/DECISIONS/worklog. |
| 2026-12-20 ~20:10 | Initial Git commit `2e2d7bc` created; `.env` confirmed ignored. |

## 6. Files created

| Path | Purpose |
|---|---|
| `.gitignore` | Python/Docker/React/Windows ignores including `.env` |
| `.env.example` | Documented environment template |
| `.env` | Local Compose env (gitignored; not committed) |
| `pyproject.toml` | Project metadata and dependencies |
| `uv.lock` | Locked dependency set from uv |
| `alembic.ini` | Alembic configuration |
| `docker-compose.yml` | `db` + `api` services |
| `apps/api/Dockerfile` | API image (Python 3.12) |
| `apps/api/afterfact/__init__.py` | Package version |
| `apps/api/afterfact/main.py` | FastAPI entrypoint |
| `apps/api/afterfact/api/health.py` | Live/ready endpoints |
| `apps/api/afterfact/core/config.py` | Pydantic settings |
| `apps/api/afterfact/db/session.py` | Engine/session/readiness check |
| `apps/api/tests/test_health.py` | Health and config tests |
| `migrations/env.py` | Env-based Alembic environment |
| `migrations/script.py.mako` | Migration template |
| `migrations/versions/20261220_0001_baseline.py` | No-op baseline revision |
| `docs/development-setup.md` | Windows PowerShell setup guide |
| `docs/WORKLOG/0002_r1_foundation_and_git_initialisation.md` | This worklog |
| Restored `docs/WORKLOG/INDEX.md` + `0001_*.md` | Recovered missing governance files |

## 7. Files modified

| Path | Modification |
|---|---|
| `docs/WORKLOG/INDEX.md` | Added 0002; marked COMPLETE |
| `docs/PROJECT_STATE.md` | R1 foundation status and validation results |
| `docs/DECISIONS.md` | Added DEC-0004, DEC-0005 |
| `docs/INDEX.md` | Linked development-setup.md |
| `apps/api/tests/test_health.py` | ruff format |
| `docker-compose.yml` / `.env.example` | Host DB port set to 15432 after conflicts |

## 8. Files deleted or moved

None.

## 9. Commands and tools

- `git init -b main`
- `irm https://astral.sh/uv/install.ps1 | iex`
- `uv python install 3.12`; `uv venv --python 3.12 .venv`; `uv pip install -e ".[dev]"`; `uv lock`
- `pytest -v` / `pytest -q`
- `ruff check .`; `ruff format`; `ruff format --check .`
- `docker compose config`; `docker compose up --build -d`; `docker compose exec api alembic upgrade head|current|history`
- `curl.exe` health checks; `docker exec … psql` version / alembic_version queries
- Started Docker Desktop when daemon was unavailable

### Dependencies installed (selected)

fastapi, uvicorn, pydantic, pydantic-settings, sqlalchemy, psycopg[binary], alembic, pytest, httpx, ruff (+ transitive graph including `opentelemetry-api` pulled by current FastAPI — not configured or used).

### PostgreSQL / pgvector

- Image: `pgvector/pgvector:1.0.0-pg19-trixie`
- Server: PostgreSQL 19.0 (Debian 19.0-2.pgdg13+1)
- Available extension `vector` default_version `1.0.0` (not created/used)

## 10. Tests and verification

| Check | Result |
|---|---|
| pytest | **6 passed**, 1 Starlette/httpx deprecation warning |
| ruff check | **All checks passed** |
| ruff format --check | **Pass** after formatting test file |
| docker compose config | **Valid** |
| Compose stack | **db healthy**, **api healthy** on `127.0.0.1:8000` / `127.0.0.1:15432` |
| `/health/live` | **HTTP 200** `{"status":"ok"}` |
| `/health/ready` | **HTTP 200** `{"status":"ready"}` |
| Alembic upgrade (container) | **Running upgrade → 20261220_0001** |
| Alembic current | **20261220_0001 (head)** |
| `alembic_version` table | **20261220_0001** |
| Host Alembic | **Failed** — Application Control blocked `psycopg_binary` DLL |

## 11. Problems encountered

1. **Missing worklog files** at task start — restored 0001 content; did not invent a new 0001 task.
2. **Python 3.12 missing** — installed via uv.
3. **Docker daemon stopped** — started Docker Desktop; waited until ready.
4. **Port 5432 bind forbidden / conflict; 5433 taken by Metabase** — published `127.0.0.1:15432` (DEC-0004).
5. **Host psycopg DLL blocked** — Alembic run via API container (DEC-0005).

## 12. Outstanding work

- Domain migrations (sources, claims, events, decisions) — next R1 task.
- Frontend scaffold not started (out of this task’s backend focus).
- No remote Git remote / push (by design).

## 13. Final result

Runnable R1 backend foundation is in place: Git repository, FastAPI health API, PostgreSQL 19 with pgvector image (unused by core), Alembic baseline applied, automated tests and lint recorded, development docs written. No temporal/business features were implemented.

## 14. Final status

COMPLETE

## 15. Next recommended task

Implement R1 temporal evidence schema and source registry: Alembic migrations for `source_documents` / `source_versions` (SHA-256, storage key, received_at), plus claim assertion/event tables with closed-open `tstzrange` semantics — still without LLM extraction or RAG.
