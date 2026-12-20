# AFTERFACT decision snapshot model (R1)

**Last updated:** 2026-12-20 20:55 IST (Asia/Kolkata)  
**Alembic revision:** `20261220_0003`  
**Decision engine:** `bank_change_v1`  
**Snapshot schema:** `decision_snapshot_v1`

## Schema diagram

```text
policy_documents 1──* policy_versions
                         │
                         │ used_by
                         ▼
                   decision_records 1──1 decision_snapshots
                         │
                         * decision_evidence ──> claim_assertions
                         │                    ──> source_versions
```

## Policy document and policy version

| Concept | Table | Notes |
|---|---|---|
| Policy document | `policy_documents` | Stable `policy_key` + title. |
| Policy version | `policy_versions` | Immutable JSON configuration, content SHA-256, closed-open `effective_during`. |

`policy_content` is validated with Pydantic (`PolicyContent`). This is not a general policy language — only the configured deterministic rule ID is supported.

`UPDATE`/`DELETE` on `policy_versions` are blocked by trigger.

## Deterministic rule: require_independent_bank_change_verification

Inputs:

- Supplier `subject_key`
- Previous bank-reference claim
- Proposed bank-reference claim
- Optional independent verification claim
- Policy version content

Outcomes:

| Outcome | When |
|---|---|
| `PASS` | Bank reference unchanged, or changed with matching independent verification |
| `REVIEW_REQUIRED` | Bank reference changed without verification, or verification mismatches proposed value |
| `INSUFFICIENT_EVIDENCE` | Missing/conflicting bank claims or missing values |

The LLM never evaluates this rule.

## Decision record model

`decision_records` stores the historical decision event: subject, type, server-calculated outcome, `valid_at` / `known_at`, policy version FK, engine version, and timestamps.

Records are immutable after insert (trigger). Callers cannot inject outcomes; `create_decision` always computes them.

## Snapshot structure

`decision_snapshots` stores one JSON proof package per decision, plus `snapshot_sha256` of its **canonical** serialisation.

Canonical hashing:

1. JSON object with sorted keys
2. Separators `,` and `:` (no whitespace)
3. UTF-8 encode
4. SHA-256 hex digest

Snapshot fields include: original cutoffs, assertion/source IDs, exact claim values, provenance, policy version ID + content hash + content, rule inputs/outputs, outcome, engine version, application version, Git commit when available.

## Evidence relationships

`decision_evidence` links a decision to exact `claim_assertions` and `source_versions` with a role and order. Unique on `(decision_record_id, assertion_id, evidence_role)`. Links are immutable.

## Historical reconstruction

`GET /api/v1/decisions/{id}/reconstruction` reloads the stored snapshot, recomputes the hash, and returns the historical package. It does **not** re-query current mutable world state to invent a new decision.

Hash mismatch → HTTP 409 integrity failure.

## Deterministic replay

`POST /api/v1/decisions/{id}/replay` re-runs the stored engine version on snapshot inputs and compares outcomes. Statuses: `match`, `divergent`, `unsupported_replay`. Never overwrites the original decision. Exact LLM replay is out of scope (no LLM in this layer).

## Transaction guarantees

Decision record + snapshot + evidence rows are written in one transaction. Any integrity failure rolls back all three.

## Example proof package (abridged)

```json
{
  "snapshot_schema_version": "decision_snapshot_v1",
  "decision_key": "D-101",
  "subject_key": "supplier:acme",
  "outcome": "REVIEW_REQUIRED",
  "valid_at": "2027-01-15T00:00:00+00:00",
  "known_at": "2027-01-20T00:00:00+00:00",
  "policy_version_id": "...",
  "policy_content_hash": "...",
  "decision_engine_version": "bank_change_v1",
  "rule_evaluation_output": {
    "outcome": "REVIEW_REQUIRED",
    "reason_codes": ["bank_change_missing_independent_verification"]
  },
  "evidence": [
    {
      "evidence_role": "previous_bank_reference",
      "object_value": {"value": "BANK-A"}
    },
    {
      "evidence_role": "proposed_bank_reference",
      "object_value": {"value": "BANK-B"}
    }
  ]
}
```

## API surface

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/v1/policies` | Register policy document |
| POST | `/api/v1/policies/{id}/versions` | Add immutable policy version |
| GET | `/api/v1/policies/{id}` | Policy + versions |
| POST | `/api/v1/decisions` | Create decision (server outcome) |
| GET | `/api/v1/decisions` | List decisions |
| GET | `/api/v1/decisions/{id}` | Original stored decision |
| GET | `/api/v1/decisions/{id}/reconstruction` | Snapshot + integrity check |
| POST | `/api/v1/decisions/{id}/replay` | Deterministic replay |

## Limitations

- `transaction_timestamp()` is transaction start, not commit time.
- Only `bank_change_v1` is supported for replay.
- No PDF/LLM/RAG/impact graph in this revision.
