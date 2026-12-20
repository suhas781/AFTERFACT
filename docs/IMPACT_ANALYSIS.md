# AFTERFACT impact analysis

**Status:** Implemented in Task 0005  
**Related:** [DEPENDENCY_MODEL.md](DEPENDENCY_MODEL.md), [TEMPORAL_DATA_MODEL.md](TEMPORAL_DATA_MODEL.md), [DECISION_SNAPSHOT_MODEL.md](DECISION_SNAPSHOT_MODEL.md)

## Change-trigger model

| Trigger type | Required reference | Meaning |
|---|---|---|
| `assertion_correction` | `trigger_assertion_id` (+ optional `related_assertion_id`) | Successor/correcting assertion; depended claim defaults to related or trigger |
| `assertion_supersession` | same | Explicit supersession framing |
| `assertion_retraction` | same | Depended claim retracted / withdrawn |
| `conflicting_assertion` | `trigger_assertion_id` | New assertion series conflicts on subject+predicate |
| `policy_version_change` | `trigger_policy_version_id` | Newer (or candidate) policy version registered |

Exactly one of assertion vs policy trigger reference is allowed per request (validated in the API schema and DB CHECK).

## Dependency-path definitions

See [DEPENDENCY_MODEL.md](DEPENDENCY_MODEL.md). Persisted cases store an explainable `dependency_path` JSON array of typed edge dicts.

## Classification rules

Deterministic, rule-based. An impact **candidate** is not proof the original decision was wrong.

| Classification | Typical conditions |
|---|---|
| `unaffected` | Valid-time non-overlap; future-only policy; same policy version; subject/predicate mismatch. **Not persisted.** |
| `informational` | Change was already known at or before `decision.known_at` |
| `review_suggested` | Conflicting source series with overlapping valid time (coexistence preserved) |
| `reassessment_required` | Correction/supersession/retraction of depended evidence, or newer policy covering `valid_at`, recorded after `known_at` |
| `blocked_pending_verification` | Reserved for unclassified assertion-change shapes |

### Assertion change gates

1. Depended assertion `valid_during` must contain `decision.valid_at` (closed-open). Else `unaffected`.
2. Trigger assertion `recorded_during.lower` must be **after** `decision.known_at`. Else `informational`.
3. Then classify by trigger type → `reassessment_required` (or blocked if unknown shape).

### Policy change gates

1. Same `policy_document_id`; trigger must be a newer `version_number`.
2. New policy `effective_during` must contain `decision.valid_at`. Else `unaffected`.
3. New policy `recorded_at` must be after `decision.known_at`. Else `informational`.
4. Else `reassessment_required`.

### Conflict gates

Shared `subject_key` + `predicate`, overlapping valid ranges, different `assertion_series_id` → `review_suggested` (never auto-invalidate).

## Temporal semantics

| Concept | Meaning |
|---|---|
| Valid time | When the fact/policy is claimed to apply |
| Recorded / known time | When the system learned the fact or when the decision’s knowledge cutoff applied |
| Decision time | Captured on the immutable decision record / snapshot |

Historical correctness (what was known then), current correctness (what is believed now), and need for reassessment are distinct. Late-arriving facts remain invisible to the original `known_at` context; impact analysis proposes review, it does not rewrite history.

## False-invalidation safeguards

- Unrelated subjects/predicates produce no cases.
- Valid-time non-overlap → unaffected.
- Future-only policy effective intervals → unaffected.
- Conflicts → review only.
- Corrections to unused claims → no cases.
- Same policy version re-analysis → unaffected / no new case.
- Missing dependency edges → notes, not silent invent.

## Deduplication

`dedupe_fingerprint` = canonical SHA-256 over decision id, trigger type, trigger refs, classification, and sorted reason codes. Unique DB constraint. Repeated analysis skips duplicates (`skipped_duplicate_fingerprints`). Impact findings are immutable; new analyses do not mutate prior cases.

## Impact case lifecycle

Append-only `impact_case_events`. Status = latest event type.

| From | Allowed next |
|---|---|
| `opened` (system) | `review_started`, `reassessment_requested`, `dismissed`, `resolved` |
| `review_started` | `reassessment_requested`, `dismissed`, `resolved` |
| `reassessment_requested` | `review_started`, `dismissed`, `resolved` |
| `dismissed` / `resolved` | (terminal) |

Repeated identical transitions are rejected. `opened` is system-only. UPDATE/DELETE on cases and events are blocked by triggers.

## API examples

```http
POST /api/v1/impact-analysis
Content-Type: application/json

{
  "trigger_type": "assertion_correction",
  "trigger_assertion_id": "<successor-uuid>",
  "related_assertion_id": "<original-assertion-uuid>"
}
```

```http
GET /api/v1/impact-cases?classification=reassessment_required&status=opened
GET /api/v1/impact-cases/{case_id}
POST /api/v1/impact-cases/{case_id}/events
{"event_type": "review_started", "actor_type": "human"}
```

Analysis response includes `analysis_id`, trigger refs, `candidate_count`, `classification_counts`, `created_impact_case_ids`, `skipped_duplicate_fingerprints`, `elapsed_ms`, and `notes`.

## Limitations / scaling

- Modest local datasets; FK indexes on impact tables; bounded SQL; listing paginated (`limit` ≤ 200).
- No Redis, workers, or graph DB.
- Conflict detection is SQL-bounded per subject+predicate, not a global scan of all decisions into Python.
- Status filter on list is applied after load of the page of cases (derived from events); large status-filtered listings may need a materialized status column later.
