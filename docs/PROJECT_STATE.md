# AFTERFACT — project state

**Last updated:** 2026-12-20 22:20 IST (Asia/Kolkata)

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
| Phase | R2 — three-screen UI verified against live API |
| Current release gate | R2 |
| Overall completion | Backend + `apps/web` three screens with OpenAPI-audited contracts and live screenshot evidence; no RAG/ATIB-100 |

## Progress

### Completed tasks

- 0001–0008 as previously recorded (`5c2da21` / docs `8d6c7bd` for 0008)
- 0009 UI contract audit + live verification (sidebar, UTC labels, seed, screenshots)

### Current task

- None — worklog 0009 complete after commit.

### Next task (recommended 0010)

- RAG baselines / Week 5 prep, **or** demo polish — still no ATIB-100 until scoped.

## Known blockers

- Host `psycopg` may be blocked by Windows Application Control; use container Alembic/pytest.
- Live OpenAI evaluation **NOT_RUN** until `OPENAI_API_KEY` is provided.
- No public HTTP claim-assertion create API (seed uses internal helpers).

## Latest validation results

| Check | Result |
|---|---|
| Backend pytest | **85 passed** |
| Frontend Vitest | **8 passed** |
| Live timeline / reconstruct / replay / impact | OK (synthetic seed) |
| Screenshots | `docs/assets/ui/01–05_*.png` |

## Latest Git commit

- `5b2ebfc` — feat: harden UI contracts and verify live investigation workflows (Task 0009)
