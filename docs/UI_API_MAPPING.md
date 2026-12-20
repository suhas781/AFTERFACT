# UI ↔ API mapping (OpenAPI-audited)

**Audited against:** live `GET /openapi.json` on 2026-12-20 (Task 0009)  
**Base URL:** `VITE_API_BASE_URL` (no trailing slash)  
**UI screens:** exactly three — Timeline, Decision Inspector, Impact Inbox

## A. Endpoints used by the frontend

| Screen | Method | Path | OpenAPI operation | Response schema |
|---|---|---|---|---|
| Evidence Timeline | `GET` | `/api/v1/timeline` | `get_timeline` | `TimelineResponse` |
| Decision Inspector | `GET` | `/api/v1/decisions` | `list_decisions` | `DecisionSummary[]` |
| Decision Inspector | `GET` | `/api/v1/decisions/{decision_id}` | `get_decision` | `DecisionDetail` |
| Decision Inspector | `GET` | `/api/v1/decisions/{decision_id}/reconstruction` | `reconstruct_decision` | `ReconstructionResponse` |
| Decision Inspector | `POST` | `/api/v1/decisions/{decision_id}/replay` | `replay_decision` | `ReplayResponse` |
| Impact Inbox | `GET` | `/api/v1/impact-cases` | `list_cases` | `ImpactCaseDetail[]` |
| Impact Inbox | `POST` | `/api/v1/impact-cases/{case_id}/events` | `add_case_event` | `ImpactCaseDetail` |

Optional (available, not required for primary screens): `GET /api/v1/impact-cases/{case_id}`.

## B. Actual response fields (do not invent)

### `TimelineEvent`

| Field | Type | UI use |
|---|---|---|
| `id` | string | React key |
| `event_type` | string | Badge + filter label |
| `title` | string | Heading |
| `subject_key` | string \| null | Subject filter match |
| `recorded_at` | date-time \| null | **Recorded time (UTC)** |
| `valid_from` / `valid_to` | date-time \| null | **Valid time interval (UTC)** |
| `decision_at` | date-time \| null | **Decision time (UTC)** — from `decided_at` |
| `received_at` | date-time \| null | **Source received time (UTC)** — never shown as valid/effective |
| `sort_at` | date-time | Sort only (prefer recorded) |
| `related_decision_id` | uuid \| null | Link to inspector |
| `related_entity_id` | uuid \| null | Entity reference |
| `summary` | object | Secondary detail |

### `DecisionDetail` (extends summary)

Required summary fields: `id`, `decision_key`, `subject_key`, `decision_type`, `outcome`, `valid_at`, `known_at`, `policy_version_id`, `decision_engine_version`, `decided_at`, `recorded_at`.

Detail adds: `policy_content_hash`, `snapshot_sha256`, `snapshot_schema_version`, `rule_results`, `evidence[]`, optional `application_version`, `git_commit`.

`DecisionOutcome` enum values from OpenAPI: **`PASS`**, **`FAIL`**, **`INSUFFICIENT_EVIDENCE`**, **`REVIEW_REQUIRED`** (not generic `approved`/`rejected`).

### `ReconstructionResponse`

`decision_id`, `integrity_ok`, `stored_snapshot_sha256`, `recomputed_snapshot_sha256`, `historical_decision` (`DecisionDetail`), `snapshot_content`, `note`.

### `ReplayResponse`

`decision_id`, `status`, `detail`; optional `original_outcome`, `replayed_outcome`, `matches_original`; `original_decision_preserved` (default true).

### `ImpactCaseDetail`

`id`, `decision_record_id`, `trigger_type`, `trigger_assertion_id`, `trigger_policy_version_id`, `classification`, `reason_codes[]`, `dependency_path[]`, `original_decision_hash`, `dedupe_fingerprint`, `created_at`, `status`, `events[]`.

Impact event create body: `event_type` required (`opened` system-only; UI uses `review_started` | `reassessment_requested` | `dismissed` | `resolved`).

## C. Timeline query parameters (OpenAPI)

| Param | Meaning |
|---|---|
| `subject` | Substring match on `subject_key` where present |
| `recorded_from` | Inclusive lower bound on recorded/sort time |
| `recorded_to` | Exclusive upper bound |
| `limit` | 1–500 (default 200) |

## D. Missing capabilities (explicit)

| Gap | Impact on UI |
|---|---|
| No `GET /api/v1/sources` list | Timeline cannot deep-link a source catalogue page (out of three-screen scope) |
| No public HTTP create for claim assertions | Demo seeding uses container script calling internal services + HTTP for policies/decisions/impact |
| No WebSocket / push | UI polls via explicit refresh / navigation |
| Timeline is aggregation only | Not a durable event log table |

## E. Integrity rules for the UI

1. Never invent response fields beyond OpenAPI.
2. Failed `fetch` → error state; never coerce to empty success.
3. Production views never inject hardcoded business entities.
4. `apps/web/src/fixtures/devNotes.ts` is labelled **DEV FIXTURE — not production data** and is not rendered in screens.
5. Reconstruction/replay are read-only relative to stored snapshots; UI never POSTs snapshot mutations.

## F. CORS / environment

- API: `CORS_ORIGINS` (comma-separated).
- Web: `VITE_API_BASE_URL`.

## G. OpenAPI source of truth

```http
GET {VITE_API_BASE_URL}/openapi.json
GET {VITE_API_BASE_URL}/docs
```
