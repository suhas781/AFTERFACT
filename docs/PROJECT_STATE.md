# AFTERFACT — project state

**Last updated:** 2026-12-20 21:55 IST (Asia/Kolkata)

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
| Phase | R2 — structured LLM extraction + span verification complete |
| Current release gate | R2 |
| Overall completion | Temporal evidence, policies/decisions, impact, PDF ingest/rules, OpenAI structured extract; no RAG/frontend/ATIB-100 |

## Progress

### Completed tasks

- 0001 governance
- 0002 foundation
- 0003 bitemporal evidence + source registry (**commit `06811a1`**)
- 0004 policy versioning + decision snapshots (**commit `9156e24`**)
- 0005 dependency-aware change impact (**commit `3af79d1`**)
- 0006 source ingestion + rule-based extraction (**commit `ff51db7`**; docs `e6b8f89`)
- 0007 structured LLM extraction + evaluation (**83 tests**; Alembic `20261220_0006`; commit pending in this close-out)

### Current task

- None — worklog 0007 complete after verification commit.

### Next task (recommended 0008)

- Three-screen React/TypeScript UI shell (Evidence timeline, Decision inspector, Impact inbox) — still no RAG/ATIB-100 unless scoped.

## Known blockers

- Host `psycopg` may be blocked by Windows Application Control; use container Alembic/pytest.
- Live OpenAI evaluation **NOT_RUN** until `OPENAI_API_KEY` is provided.
- Public README URLs remain placeholders.

## Known technical risks

- Host DB port `15432`; Compose API URL must use `db` (DEC-0004/0007).
- Blob/DB crash window may leave orphan files under `/data/sources`.
- `transaction_timestamp()` ≠ commit time.
- Only `bank_change_v1` is replay-supported.
- Exact future LLM response replay is not guaranteed.
- Six-week / 10 Jan 2027 kill criterion.

## Field naming note

`independent_verification` (extraction field) → `bank_reference_independent_verification` (claim predicate). Intentional Task 0006 alias; unchanged for 0007.

## Latest validation results

| Check | Result |
|---|---|
| Task 0006 commits | `ff51db7` / docs `e6b8f89` |
| Alembic | `20261220_0006 (head)` |
| Container pytest | **83 passed** |
| Ruff check | clean |
| Ruff format (0007 paths) | clean |
| Health live/ready | OK |
| Live OpenAI eval | **NOT_RUN** |
| Mock extraction eval | rule exact 0.90; GT-aligned mock LLM 0.975 |
| Mock PI contracts | 15/15 |
| Provider / model | OpenAI / `gpt-4o-mini` (configurable) |

## Latest Git commit

- HEAD before 0007 close-out: `e6b8f89`
- Task 0007 feat commit hash: filled immediately after commit.
