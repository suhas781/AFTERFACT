# AFTERFACT local development setup (Windows 11 / PowerShell)

Instructions for running the R1 foundation stack on Windows 11 with PowerShell.

**Last updated:** 2026-12-20 22:15 IST (Asia/Kolkata)

## Prerequisites

- Docker Desktop (Linux engine) running
- Git
- [`uv`](https://docs.astral.sh/uv/) (recommended) or Python 3.12+
- PowerShell 5+ / PowerShell 7+

## 1. Clone / open the repository

```powershell
cd C:\AFTERFACT
```

## 2. Environment file

```powershell
Copy-Item .env.example .env
```

Edit `.env` if you change the local password. Do not commit `.env`.

Default Compose `DATABASE_URL` uses Docker DNS hostname `db`. That is correct for the API container.

## 3. Python virtual environment (host tooling)

```powershell
# Ensure uv is on PATH for this session
$env:Path = "$env:USERPROFILE\.local\bin;$env:Path"

uv python install 3.12
uv venv --python 3.12 .venv
.\.venv\Scripts\Activate.ps1
uv pip install -e ".[dev]"
```

## 4. Start PostgreSQL 19 + API

```powershell
docker compose up --build -d
docker compose ps
```

Pinned database image: `pgvector/pgvector:1.0.0-pg19-trixie` (PostgreSQL 19 + pgvector 1.0.0 available; not used by the core API).

Published ports (loopback only):

| Service | Host | Container |
|---|---|---|
| API | `127.0.0.1:8000` | `8000` |
| PostgreSQL | `127.0.0.1:15432` | `5432` |

Host port **15432** is used because `5432`/`5433` were already occupied on the development machine. Inside Compose, services still connect to `db:5432`.

Persistent volumes:

| Volume | Mount | Purpose |
|---|---|---|
| `afterfact_pgdata` | `/var/lib/postgresql` | PostgreSQL data |
| `afterfact_source_data` | `/data/sources` | Opaque PDF blobs (`SOURCE_STORAGE_ROOT`) |

Upload PDFs via `POST /api/v1/sources/{source_id}/upload` (multipart). Do not expose host paths in clients.

## 5. Health checks

```powershell
curl.exe -s http://127.0.0.1:8000/health/live
curl.exe -s -w "`nHTTP %{http_code}`n" http://127.0.0.1:8000/health/ready
```

Expected:

- Live: `{"status":"ok"}` with HTTP 200
- Ready: `{"status":"ready"}` with HTTP 200 when the database is reachable

## 6. Alembic baseline

Prefer running Alembic **inside the API container** (avoids host DLL / Application Control issues with `psycopg` binaries on some Windows policies):

```powershell
docker compose exec api alembic upgrade head
docker compose exec api alembic current
```

Expected current revision: `20261220_0005 (head)` (after task 0006 ingestion schema).

### Integration tests (isolated database)

```powershell
docker compose exec db psql -U afterfact -d afterfact -tc "SELECT 1 FROM pg_database WHERE datname='afterfact_test'" `
  | ForEach-Object { if (-not $_.Trim()) { docker compose exec db psql -U afterfact -d afterfact -c "CREATE DATABASE afterfact_test" } }

docker compose exec `
  -e DATABASE_URL=postgresql+psycopg://afterfact:replace_with_local_password@db:5432/afterfact_test `
  -e AFTERFACT_TEST_DATABASE_URL=postgresql+psycopg://afterfact:replace_with_local_password@db:5432/afterfact_test `
  -w /app api pytest -v apps/api/tests
```

Do not truncate or drop the primary `afterfact` database for ordinary test cleanup.

Host-side Alembic against the published port (if your machine allows the psycopg binary):

```powershell
$env:DATABASE_URL = "postgresql+psycopg://afterfact:replace_with_local_password@127.0.0.1:15432/afterfact"
alembic upgrade head
alembic current
```

## 7. Tests and lint (host)

```powershell
.\.venv\Scripts\Activate.ps1
pytest -v
ruff check .
ruff format --check .
```

## 8. Stop the stack

```powershell
docker compose down
```

Data persists in the Docker volume `afterfact_pgdata` unless you run `docker compose down -v`.

## Notes

- No Redis, Celery, Kafka or other brokers are part of v1.1.
- pgvector is present in the image for future RAG baselines only; do not create embedding tables in the core schema during R1 foundation.
- Original v1.1 specification files at the repository root must not be rewritten.
