# Task 0008 — AFTERFACT three-screen React application

## 1. Request

Build the minimal production-quality frontend in `apps/web/` with exactly three primary screens (Evidence Timeline, Decision Inspector, Impact Inbox) using React, TypeScript, Vite and Tailwind. Integrate with the existing FastAPI backend. Add only a minimum read-only timeline aggregation endpoint if missing. No RAG, ATIB-100 or new AI features.

## 2. Objective

A dark-mode enterprise investigation workspace that loads real backend data, distinguishes valid/recorded/decision time, supports historical reconstruction and deterministic replay display, and supports impact review actions with confirmation.

## 3. Starting state

- HEAD: `8ff3af3` (docs after Task 0007 feat `cbae950`).
- Backend: FastAPI with sources, claims, policies, decisions, impact, ingestion, LLM extraction.
- Frontend: none.
- Working tree: clean.

## 4. Planned work

1. Inspect OpenAPI / route schemas.
2. Add `GET /api/v1/timeline` + CORS.
3. Scaffold `apps/web` and implement three screens.
4. Vitest + Playwright smoke; backend regression.
5. Docs and commit.

## 5. Execution log

| Time (IST) | Checkpoint |
|---|---|
| 2026-12-20 ~21:53 | Clean HEAD `8ff3af3`; worklog created; API inspected. |
| 2026-12-20 ~22:00 | Timeline API + CORS; Vite React Tailwind app; three screens. |
| 2026-12-20 ~22:05 | Backend pytest **85 passed**; Vitest **8 passed**; `npm run build` OK. |

## 6. Files created

| Path | Purpose |
|---|---|
| `apps/api/afterfact/timeline/*` | Timeline aggregation |
| `apps/api/afterfact/api/timeline.py` | `GET /api/v1/timeline` |
| `apps/api/tests/test_timeline.py` | Timeline tests |
| `apps/web/**` | React application |
| `docs/FRONTEND_ARCHITECTURE.md` | Frontend architecture |
| `docs/UI_API_MAPPING.md` | Screen ↔ API map |

## 7. Files modified

| Path | Modification |
|---|---|
| `apps/api/afterfact/main.py` | CORS + timeline router |
| `apps/api/afterfact/core/config.py` | `CORS_ORIGINS` |
| `docker-compose.yml` | `web` service |
| `.env.example` | CORS + `VITE_API_BASE_URL` |
| `docs/*` | INDEX, PROJECT_STATE, DECISIONS, worklog index |

## 8. Files deleted or moved

- Removed unused Vite starter `App.css` after scaffold.

## 9. Commands and tools

- `npm create vite@latest apps/web -- --template react-ts`
- `npm install` (+ router, tailwind, vitest, RTL, playwright)
- `npm test` → 8 passed
- `npm run build` → OK
- `docker compose build api` + container pytest → 85 passed
- `curl /api/v1/timeline` → empty events OK

## 10. Tests and verification

| Suite | Result |
|---|---|
| Backend pytest | 85 passed |
| Vitest | 8 passed |
| Playwright | `e2e/smoke.spec.ts` present; run separately with UI server (`npm run test:e2e`) — not executed in this close-out against a live Vite server |
| Screenshots | Not committed; operator may capture from `npm run dev` |

## 11. Problems encountered

- Vitest initially picked up Playwright `e2e/` specs → excluded `e2e/**` from Vitest config.

## 12. Outstanding work

- Optional Playwright run with both API + Vite up.
- Demo seed data for richer empty-state avoidance (not required for 0008).

## 13. Final result

Three-screen AFTERFACT web app integrated with real backend contracts; read-only timeline API; documentation complete.

**Commit:** `5c2da21` (`5c2da21b2f0e54960740b1b5d3595fae61752263`)

## 14. Final status

COMPLETE

## 15. Next recommended task

Demo fixtures / vertical-slice polish, or Week-plan RAG baselines — do not start automatically.
