# AFTERFACT — project state

**Last updated:** 2026-12-20 22:05 IST (Asia/Kolkata)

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
| Phase | R2 — three-screen React investigation UI complete |
| Current release gate | R2 |
| Overall completion | Backend temporal/decision/impact/ingest/LLM extract + `apps/web` three screens; no RAG/ATIB-100 |

## Progress

### Completed tasks

- 0001–0007 as previously recorded (`cbae950` / docs `8ff3af3` for 0007)
- 0008 three-screen React application (**commit `5c2da21`**; `apps/web/`; timeline API; Vitest 8; backend 85)

### Current task

- None — worklog 0008 complete after commit.

### Next task (recommended 0009)

- Demo data seeding / vertical-slice polish for Week 1–2 checkpoint, **or** RAG baselines — still no ATIB-100 until Week 5 scope.

## Known blockers

- Host `psycopg` may be blocked by Windows Application Control; use container Alembic/pytest.
- Live OpenAI evaluation **NOT_RUN** until `OPENAI_API_KEY` is provided.
- Public README URLs remain placeholders.

## Known technical risks

- Host DB port `15432`; Compose API URL must use `db`.
- Timeline aggregation is read-only over current tables; large datasets may need pagination later.
- Exact future LLM response replay is not guaranteed.
- Six-week / 10 Jan 2027 kill criterion.

## Latest validation results

| Check | Result |
|---|---|
| Backend container pytest | **85 passed** |
| Frontend Vitest | **8 passed** |
| Frontend `npm run build` | OK |
| Playwright e2e | Available via `npm run test:e2e` (separate from Vitest) |
| Timeline API | `GET /api/v1/timeline` OK |
| Health live/ready | OK |
| Ruff (0008 backend paths) | clean |

## Latest Git commit

- `5c2da21` — feat: add three-screen React investigation UI
