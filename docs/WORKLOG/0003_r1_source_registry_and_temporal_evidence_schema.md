# Task 0003 — R1 source registry and bitemporal claim schema

## 1. Request

Implement the first temporal evidence data layer: four Alembic tables, assertion-series semantics with closed-open ranges, as-of query API, minimal source registry HTTP endpoints, and automated tests — without LLM, RAG, graph, or frontend work.

## 2. Objective

Deliver a verified bitemporal claim schema and source registry so later R1 work can record immutable sources and query assertions by `(valid_at, known_at)`.

## 3. Starting state

- Alembic head: `20261220_0001`.
- Compose stack healthy; no domain tables.
- Host `psycopg` may be blocked; DB work via Docker.

## 4. Planned work

Completed as planned: migration `20261220_0002`, models/services/API, isolated `afterfact_test` tests, docs.

## 5. Execution log

| Time (IST) | Checkpoint |
|---|---|
| ~19:58 | Created worklog 0003 IN_PROGRESS; restored index entry. |
| ~20:00 | Wrote migration with tables, btree_gist, triggers, indexes. |
| ~20:05 | Models, temporal ranges/queries/assertions, source schemas/service/router. |
| ~20:08 | Integration tests + conftest for `afterfact_test`. |
| ~20:10 | Compose API DATABASE_URL fixed to hostname `db` (DEC-0007). |
| ~20:12 | Migration applied on dev DB → `20261220_0002`. |
| ~20:15 | Fixed naive `transaction_timestamp` handling; SQL cast binding; as-of test timing. |
| ~20:20 | Container pytest **28 passed**; isolated downgrade/upgrade verified. |
| ~20:25 | Wrote `TEMPORAL_DATA_MODEL.md`; updated DECISIONS/PROJECT_STATE/INDEX/worklog. |

## 6. Files created

| Path | Purpose |
|---|---|
| `migrations/versions/20261220_0002_source_registry_and_temporal_claims.py` | Schema migration |
| `apps/api/afterfact/db/base.py` | Declarative base |
| `apps/api/afterfact/db/models.py` | ORM models |
| `apps/api/afterfact/temporal/*` | Ranges, as-of query, supersession |
| `apps/api/afterfact/sources/*` | Schemas + service |
| `apps/api/afterfact/api/sources.py` | HTTP routes |
| `apps/api/tests/conftest.py` | Isolated DB fixtures |
| `apps/api/tests/test_source_registry.py` | Source API/immutability tests |
| `apps/api/tests/test_temporal_ranges.py` | Range constraint tests |
| `apps/api/tests/test_bitemporal_assertions.py` | As-of / supersession tests |
| `docs/TEMPORAL_DATA_MODEL.md` | Temporal semantics documentation |
| `docs/WORKLOG/0003_r1_source_registry_and_temporal_evidence_schema.md` | This worklog |

## 7. Files modified

| Path | Modification |
|---|---|
| `apps/api/afterfact/main.py` | Mount sources router |
| `apps/api/afterfact/db/__init__.py` | Export models |
| `apps/api/afterfact/core/config.py` | Default host DB port 15432 |
| `apps/api/Dockerfile` | Install `.[dev]` for container pytest |
| `docker-compose.yml` | Hardcode API `DATABASE_URL` to `db` |
| `pyproject.toml` | Ignore Ruff B008 for FastAPI Depends |
| `docs/DECISIONS.md` | DEC-0006, DEC-0007 |
| `docs/PROJECT_STATE.md` | R1 temporal progress |
| `docs/INDEX.md` | Link temporal model |
| `docs/WORKLOG/INDEX.md` | 0003 COMPLETE |

## 8. Files deleted or moved

None.

## 9. Commands and tools

- `docker compose up --build -d api`
- `docker compose exec api alembic upgrade head` / `current`
- Isolated: `alembic downgrade 20261220_0001` then `upgrade head` on `afterfact_test`
- `docker compose exec … api pytest -q apps/api/tests` → 28 passed
- Host: `pytest apps/api/tests/test_health.py` → 6 passed; `ruff check` / `ruff format`

## 10. Tests and verification

| Check | Result |
|---|---|
| Container pytest | **28 passed**, 2 warnings |
| Host health tests | **6 passed** |
| Ruff | Passed after format |
| Dev migration | `20261220_0002` |
| Isolated downgrade/upgrade | Verified on `afterfact_test` only |
| Health endpoints | live ok, ready ready |
| Tables/FKs/constraints/triggers/GiST/`btree_gist` | Verified via `\d` / catalog queries |

## 11. Problems encountered

1. Host `DATABASE_URL` interpolated into Compose → API pointed at 127.0.0.1 — fixed DEC-0007.  
2. `timezone('utc', transaction_timestamp())` returned naive datetime — use timestamptz `transaction_timestamp()`.  
3. As-of test used `lower+1 minute`, which fell after supersession close — use inclusive lower bound.  
4. SQLAlchemy/`psycopg` rejected `:ts::timestamptz` — use `CAST(:ts AS timestamptz)`.

## 12. Outstanding work

- File upload / PDF parse / LLM extraction (later).  
- Decision snapshots and impact graph (later).  
- Git commit of task 0003 (not requested in this task text).

## 13. Final result

R1 temporal evidence schema and source registry are implemented, migrated, tested, and documented. Conflicting series coexist; supersession is atomic; historical as-of queries work; immutability is enforced in PostgreSQL.

## 14. Final status

COMPLETE

## 15. Next recommended task

Add source content storage + text-readable PDF registration/parsing (still no LLM), or begin policy/decision snapshot tables for the supplier bank-reference vertical slice — keep three-screen UI deferred until R2.
