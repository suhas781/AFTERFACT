# Task 0004 — Policy versioning and immutable decision snapshots

## 1. Request

Build the first decision-persistence layer: immutable policy versions, deterministic bank-reference change rule, decision records with evidence links, immutable hashed snapshots, historical reconstruction, and deterministic replay — without LLM/RAG/graph/frontend.

## 2. Objective

Persist versioned policies and immutable decision snapshots on top of the Task 0003 temporal evidence layer so historical decisions can be inspected, reconstructed, and deterministically replayed.

## 3. Starting state

- Git: Task 0003 committed as `06811a1`.
- Alembic head was `20261220_0002`.
- Container pytest baseline: 28 passed.

## 4. Planned work

Completed as planned.

## 5. Execution log

| Time (IST) | Checkpoint |
|---|---|
| ~20:18 | Read docs; verified Task 0003 tests (28 passed); committed `06811a1`. |
| ~20:20 | Created worklog 0004 IN_PROGRESS. |
| ~20:25 | Migration `20261220_0003` + models. |
| ~20:35 | Policy rule/service + decision service/APIs. |
| ~20:45 | Tests; fixed IntegrityError handling, trigger disable, monkeypatch target. |
| ~20:55 | Container pytest **41 passed**; docs updated. |

## 6. Files created

| Path | Purpose |
|---|---|
| `migrations/versions/20261220_0003_policies_and_decision_snapshots.py` | Schema |
| `apps/api/afterfact/policies/*` | Policy schemas, rule, service |
| `apps/api/afterfact/decisions/*` | Decision schemas/service |
| `apps/api/afterfact/api/policies.py` | Policy HTTP API |
| `apps/api/afterfact/api/decisions.py` | Decision HTTP API |
| `apps/api/afterfact/core/canonical.py` | Canonical JSON hashing |
| `apps/api/tests/test_policies.py` | Policy/rule tests |
| `apps/api/tests/test_decisions.py` | Decision/reconstruction/replay tests |
| `docs/DECISION_SNAPSHOT_MODEL.md` | Decision model docs |
| `docs/WORKLOG/0004_*.md` | This worklog |

## 7. Files modified

| Path | Modification |
|---|---|
| `apps/api/afterfact/db/models.py` | Policy + decision ORM |
| `apps/api/afterfact/main.py` | Mount routers |
| `apps/api/tests/conftest.py` | Truncate new tables |
| `docs/DECISIONS.md` | DEC-0008 |
| `docs/PROJECT_STATE.md` / `INDEX.md` / `WORKLOG/INDEX.md` | Status |

## 8. Files deleted or moved

None.

## 9. Commands and tools

- `git commit` for Task 0003 → `06811a1`
- `docker compose up --build -d api`
- `docker compose exec api alembic upgrade head` → `20261220_0003`
- `docker compose exec … api pytest -q apps/api/tests` → 41 passed
- `ruff check` / `ruff format`

## 10. Tests and verification

| Check | Result |
|---|---|
| Container pytest | **41 passed** |
| Migration | `20261220_0003` on dev DB |
| Snapshot integrity (tamper) | HTTP 409 |
| Replay match / unsupported / divergent | Passed |
| Rollback on duplicate decision_key | Passed |
| Health endpoints | Operational (stack healthy) |

## 11. Problems encountered

1. Duplicate-key error raised on `flush`, not `commit` — wrapped full write path.  
2. `DISABLE TRIGGER ALL` needs superuser — switched to named user triggers.  
3. Monkeypatch must target `afterfact.decisions.service.evaluate_with_engine`.

## 12. Outstanding work

- Optional Git commit for Task 0004 (not auto-committed).  
- Impact graph / PDF ingest / LLM extraction remain future tasks.

## 13. Final result

Policy versions and immutable decision snapshots are implemented, migrated, tested, and documented. Outcomes are server-calculated; reconstruction and deterministic replay work; later data cannot rewrite snapshots.

## 14. Final status

COMPLETE

## 15. Next recommended task

Task 0005: dependency-aware change-impact analysis (typed edges + impact inbox API), still without frontend/LLM/RAG.
