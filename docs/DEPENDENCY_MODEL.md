# AFTERFACT dependency model (R2 impact engine)

**Status:** Implemented in Task 0005 (Alembic `20261220_0004`)  
**Scope:** Typed dependency paths required by the current evidence and decision workflow — not a general-purpose graph database.

## Node types

| Node type | Backing table | Identifier |
|---|---|---|
| `source_version` | `source_versions` | UUID |
| `claim_assertion` | `claim_assertions` | UUID |
| `decision_record` | `decision_records` | UUID |
| `policy_version` | `policy_versions` | UUID |

## Edge types

Edges are exposed by the read-only SQL view `dependency_edges`. There is no duplicate relationship table.

| Edge type | Source → target | Role | Relationship source |
|---|---|---|---|
| `source_to_claim` | `source_version` → `claim_assertion` | `supports` | `claim_assertions.source_version_id` (FK); `relationship_id` = assertion id |
| `claim_to_decision` | `claim_assertion` → `decision_record` | evidence role from `decision_evidence` | `decision_evidence` row; `relationship_id` = evidence link id |
| `policy_to_decision` | `policy_version` → `decision_record` | `governing_policy` | `decision_records.policy_version_id` (FK); `relationship_id` = decision id |

Each edge exposes: `edge_type`, `source_node_type`, `source_node_id`, `target_node_type`, `target_node_id`, `dependency_role`, `relationship_id`.

## Traversal rules (supported paths only)

1. **Evidence path:** `source_version → claim_assertion → decision_record`  
   Built by joining `source_to_claim` and `claim_to_decision` for a specific assertion and decision.
2. **Policy path:** `policy_version → decision_record`  
   Built from `policy_to_decision` for a specific policy version and decision.

Impact analysis may append **explanation-only** metadata edges that are not in the view:

- `assertion_lifecycle` — correction / supersession / retraction linkage supplied by the trigger payload
- `conflict_with` — conflicting assertion series vs depended claim
- `policy_version_successor` — newer policy version relative to the decision’s governing version

These explanation edges are stored on the impact case `dependency_path` JSONB; they are not alternate sources of truth for FK relationships.

## Supported impact paths

| Trigger | Path used |
|---|---|
| Assertion correction / supersession / retraction | Find `claim_to_decision` for the depended assertion; attach lifecycle explanation |
| Conflicting assertion | Find decisions whose evidence claims share `subject_key` + `predicate` but a different `assertion_series_id` |
| Policy version change | Find decisions whose `policy_version` belongs to the same `policy_document` |

## Explicit non-goals

- Arbitrary multi-hop graph queries
- Transitive closure across unrelated subjects
- Inferring dependencies not present in FKs / `decision_evidence`
- Mutating historical decisions based on graph walk results

## Known limitations

- Only decisions with explicit `decision_evidence` rows are reachable from claims.
- Policy impact is scoped to the same `policy_document_id`, not cross-policy similarity.
- Conflict detection is subject+predicate overlap only; object-value equality is not required for “conflict” classification (review is suggested when series differ and valid times overlap).
- Empty or broken edge sets are reported in analysis `notes` rather than invented.
