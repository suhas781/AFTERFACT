# Task 0005 — Dependency-aware change impact engine

## 1. Request

Build the first deterministic dependency-aware change-impact engine: typed edges from existing FKs, assertion/policy/conflict triggers, impact classifications, persisted impact cases with append-only events, and APIs — without LLM/RAG/frontend.

## 2. Objective

Identify historical decisions that may need reassessment when relied-upon evidence or policies change, with false-invalidation protections and explainable dependency paths.

## 3. Starting state

- Task 0004 committed: `9156e24`.
- Alembic head before task: `20261220_0003`.
- Existing relationships: SourceVersion→ClaimAssertion→DecisionEvidence→DecisionRecord; PolicyVersion→DecisionRecord.
- Container pytest baseline: 41 passed.

## 4. Planned work

1. Alembic `20261220_0004`: `dependency_edges` view, `impact_cases`, `impact_case_events`.
2. Impact analysis service with temporal checks + classifications.
3. APIs: analyse, list/get cases, case events.
4. False-invalidation + lifecycle tests; regression.
5. `docs/DEPENDENCY_MODEL.md`, `docs/IMPACT_ANALYSIS.md`.

## 5. Existing relationships (inspected)

- `claim_assertions.source_version_id` → source_to_claim
- `decision_evidence(assertion_id, decision_record_id, evidence_role)` → claim_to_decision
- `decision_records.policy_version_id` → policy_to_decision
- No prior impact tables; no duplicate graph store.

## 6. Proposed dependency model

Prefer `dependency_edges` VIEW over a competing edge table. Supported paths only (evidence + policy). See `docs/DEPENDENCY_MODEL.md`.

## 7. Change-detection rules

- Assertion correction/supersession/retraction: depended claim → decisions; valid_at containment; recorded after known_at.
- Policy version change: same policy document; effective covers valid_at; recorded after known_at.
- Conflicting assertion: other series, same subject+predicate, overlapping valid time → review_suggested.

## 8. Impact classifications

`unaffected` (not persisted), `informational`, `review_suggested`, `reassessment_required`, `blocked_pending_verification` with explicit reason codes.

## 9. Tests executed

False-invalidation, dependency edges, assertion/policy/conflict impact, case lifecycle, snapshot integrity, regression of 0002–0004 suites.

## 10. Execution log

| Time (IST) | Checkpoint |
|---|---|
| 2026-12-20 ~20:28 | Verified/committed Task 0004 (`9156e24`); created this worklog. |
| 2026-12-20 | Migration `20261220_0004`, models, service, API, tests, docs. |
| 2026-12-20 | Container: alembic → `20261220_0004`; ruff clean; **56 passed**; sample `elapsed_ms` ≈ 31. |

## 11. Files changed

- `migrations/versions/20261220_0004_impact_cases_and_dependency_view.py`
- `apps/api/afterfact/db/models.py`, `db/__init__.py`
- `apps/api/afterfact/impact/*`, `apps/api/afterfact/api/impact.py`
- `apps/api/afterfact/main.py`, `apps/api/tests/conftest.py`, `apps/api/tests/test_impact.py`
- `docs/DEPENDENCY_MODEL.md`, `docs/IMPACT_ANALYSIS.md`, `docs/PROJECT_STATE.md`, `docs/DECISIONS.md`, `docs/INDEX.md`, `docs/WORKLOG/*`

## 12. Commands run

```text
docker compose build api
docker compose up -d db
docker compose run --rm -e DATABASE_URL=…@db:5432/afterfact api alembic upgrade head
docker compose run --rm …@afterfact_test api sh -c "ruff check apps/api && pytest -q"
```

## 13. Test results

| Suite | Result |
|---|---|
| Full container pytest | **56 passed** (was 41) |
| Impact tests | 15 passed |
| Ruff | clean |
| Sample analysis `elapsed_ms` | **31.275** |

False-invalidation coverage: unrelated assertion, valid-time non-overlap, future-only policy, conflicting source (review only), unused claim correction, dedupe, same policy version, missing dependency notes, snapshot corruption → 409, decisions/snapshots unchanged.

## 14. Final status

COMPLETE (uncommitted pending user request)

## 15. Outstanding work / recommended next

- Optional: persist derived case status column for large filtered listings.
- Task 0006: source blob storage + PDF text extraction, or impact review UX (still no LLM/RAG unless scoped).
