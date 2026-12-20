# UI ↔ API mapping

**Status:** Task 0008  
**Base URL:** `VITE_API_BASE_URL` (no trailing slash)

## Endpoints used by the UI

| Screen | Method | Path | Purpose |
|---|---|---|---|
| Evidence Timeline | `GET` | `/api/v1/timeline` | Aggregated chronology (`subject`, `recorded_from`, `recorded_to`, `limit`) |
| Decision Inspector | `GET` | `/api/v1/decisions` | Decision list |
| Decision Inspector | `GET` | `/api/v1/decisions/{id}` | Decision detail + evidence + rule_results |
| Decision Inspector | `GET` | `/api/v1/decisions/{id}/reconstruction` | Historical reconstruction (read-only) |
| Decision Inspector | `POST` | `/api/v1/decisions/{id}/replay` | Deterministic replay (does not mutate snapshot) |
| Impact Inbox | `GET` | `/api/v1/impact-cases` | List/filter (`classification`, `status`, `limit`) |
| Impact Inbox | `POST` | `/api/v1/impact-cases/{id}/events` | Lifecycle actions |

## Timeline event types

| `event_type` | Source tables |
|---|---|
| `source_registration` | `source_documents` |
| `source_version_received` | `source_versions` (`received_at` ≠ valid time) |
| `pdf_extraction` | `source_extractions` |
| `claim_assertion` | `claim_assertions` |
| `claim_correction` | `claim_assertion_events` |
| `policy_version` | `policy_versions` |
| `decision_creation` | `decision_records` |
| `impact_case_creation` | `impact_cases` (+ decision subject) |

## Temporal fields on timeline events

| Field | Meaning |
|---|---|
| `recorded_at` | When AFTERFACT recorded the event |
| `valid_from` / `valid_to` | Real-world validity (closed-open when interval) |
| `decision_at` | Decision `decided_at` |
| `received_at` | Source version receipt time only |

## Impact actions → event types

| UI action | `event_type` |
|---|---|
| Start review | `review_started` |
| Request reassessment | `reassessment_requested` |
| Dismiss | `dismissed` |
| Resolve | `resolved` |

UI shows a confirmation dialog; local state updates only after HTTP 201 success.

## CORS

API setting `CORS_ORIGINS` (comma-separated). Default includes Vite `http://127.0.0.1:5173` and `http://localhost:5173`.

## OpenAPI

Browse live schemas at `{VITE_API_BASE_URL}/docs` when the API is running.
