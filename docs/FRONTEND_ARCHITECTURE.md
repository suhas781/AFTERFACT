# AFTERFACT frontend architecture

**Status:** Implemented in Task 0008  
**App path:** `apps/web/`

## Stack

| Layer | Choice |
|---|---|
| Framework | React 19 + TypeScript |
| Build | Vite 8 |
| Styling | Tailwind CSS 4 (`@tailwindcss/vite`) |
| Routing | `react-router-dom` |
| Unit tests | Vitest + React Testing Library |
| E2E | Playwright (smoke routes) |

## Screens (exactly three)

| Route | Screen |
|---|---|
| `/` | Evidence Timeline |
| `/decisions`, `/decisions/:decisionId` | Decision Inspector |
| `/impact` | Impact Inbox |

No authentication, multi-tenancy, RAG UI, chatbot, or extra primary screens.

## Application shell

Sidebar navigation (desktop) with clearly active route; stacked nav on small screens. Page headers and compact panels are consistent across the three screens. Timestamps are labelled with explicit temporal dimension names and **UTC**.

## Component hierarchy

```
AppShell (sidebar)
  ├── EvidenceTimelinePage
  ├── DecisionInspectorPage
  └── ImpactInboxPage

Shared: StatusBadge, StatePanel (loading/empty/error), ConfirmDialog
API: api/client.ts, api/endpoints.ts, api/types.ts
```

Contract map (OpenAPI-audited): [UI_API_MAPPING.md](UI_API_MAPPING.md)  
Live verification: [UI_LIVE_VERIFICATION.md](UI_LIVE_VERIFICATION.md)

## Visual system

Dark charcoal/navy workspace, IBM Plex Sans, restrained teal accents, amber for review, red for conflicts, green for verified. Desktop-first; usable on mobile via stacked filters and nav.

## Environment

```bash
# apps/web/.env
VITE_API_BASE_URL=http://127.0.0.1:8000
```

Never hardcode API hosts in application code.

## Local run

```powershell
# API
docker compose up -d db api

# Frontend (dev)
cd apps/web
npm install
npm run dev
```

Compose also builds a static nginx image as service `web` on `127.0.0.1:5173`.

## Testing

```powershell
cd apps/web
npm test
# optional: npm run test:e2e  (requires UI server)
```

## Known limitations

- Timeline aggregates on the API; large datasets may need pagination indexes later.
- Playwright smoke does not seed backend fixtures.
- Screenshots are optional operator captures; not committed by default.
