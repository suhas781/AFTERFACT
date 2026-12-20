# AFTERFACT temporal data model (R1)

**Last updated:** 2026-12-20 20:25 IST (Asia/Kolkata)  
**Alembic revision:** `20261220_0002`

This document describes the first temporal evidence layer. It refines Blueprint §9 field names for assertion-series versioning while preserving closed-open bitemporal semantics.

## Schema diagram

```text
source_documents 1──* source_versions
                         │
                         │ 1
                         │
                         * claim_assertions
                         │
                         * claim_assertion_events
```

## Source document versus source version

| Concept | Table | Meaning |
|---|---|---|
| Source document | `source_documents` | Logical identity of a source (e.g. “Supplier bank letter”). |
| Source version | `source_versions` | One immutable received artefact version with SHA-256, media type, size, and received/recorded timestamps. |

- `storage_uri` is metadata only in this revision; file upload/parsing is out of scope.
- A SHA-256 digest proves **content identity relative to a known hash**, not publisher authenticity.
- `source_versions` rows cannot be `UPDATE`d or `DELETE`d (database trigger).

Allowed `source_type` values: `pdf`, `xlsx`, `email`, `api_record`, `other`.  
XLSX **ingestion** remains out of v1.1 scope even though the type token exists for future fixtures.

## Assertion series versus assertion version

| Concept | Field | Meaning |
|---|---|---|
| Assertion series | `assertion_series_id` | Successive versions of the **same logical source-backed assertion**. |
| Assertion version | `version_number` + row `id` | One immutable content snapshot within a series. |

Example — same series (correction):

1. Version 1: bank account A  
2. Version 2: corrected bank account B  

Correction procedure (single transaction):

1. `SELECT … FOR UPDATE` the current open version.  
2. Close its `recorded_during` upper bound to `transaction_timestamp()`.  
3. Insert version 2 with `recorded_during = [txn_time, )`.  
4. Append lifecycle events (`superseded`, `asserted`, `corrected`).  
5. Commit atomically.

Different sources that conflict **must** use different `assertion_series_id` values and coexist. Conflicts are evidence, not uniqueness violations.

## Valid time and recorded time

| Axis | Column | Meaning |
|---|---|---|
| Valid time | `valid_during` (`tstzrange`) | When the assertion claims the fact applied in the world. |
| Recorded time | `recorded_during` (`tstzrange`) | When that assertion version was represented in AFTERFACT. |

Both ranges use **closed-open** semantics: `[lower, upper)`.

- Lower bound inclusive; upper bound exclusive.  
- Unbounded upper (`[t, )`) means ongoing.  
- Empty ranges forbidden; lower bound must be finite.  
- Enforced by CHECK constraints on both range columns.

## Conflict coexistence

There is **no** exclusion constraint across all assertions sharing a subject/predicate.  
Only within one `assertion_series_id` are `recorded_during` intervals forbidden from overlapping (`EXCLUDE USING gist` via `btree_gist`).

## Correction behaviour

- Content, `valid_during`, provenance, and series identity on an existing row are immutable.  
- The **only** permitted `UPDATE` on `claim_assertions` is closing a previously unbounded `recorded_during` exactly once.  
- Deleting assertions is forbidden.  
- New information creates a new version row.

## Append-only events

`claim_assertion_events` records lifecycle facts:

`asserted`, `verified`, `disputed`, `corrected`, `superseded`, `retracted`

Events cannot be updated or deleted. Mutable “current status” columns are not a source of truth.

## Transaction timestamp limitations

Writes use PostgreSQL `transaction_timestamp()` as the consistent recorded-time instant for a transaction. That value is the **transaction start** time, not the exact physical commit time. Document this limitation in demos and interviews.

## Historical as-of query

```text
get_assertions_as_of(valid_at, known_at)
```

Returns rows where:

```sql
valid_during @> :valid_at
AND recorded_during @> :known_at
```

Late-arriving corrections do not appear for a `known_at` earlier than their recorded interval. Historical versions remain queryable for reconstruction.

### Example

```python
from datetime import UTC, datetime
from afterfact.temporal.queries import get_assertions_as_of

rows = get_assertions_as_of(
    session,
    valid_at=datetime(2027, 1, 15, tzinfo=UTC),
    known_at=datetime(2027, 1, 12, tzinfo=UTC),
    subject_key="supplier:acme",
)
```

## Indexes

- btree: `source_document_id`, `source_version_id`, `assertion_series_id`, `subject_key`, event `assertion_id`
- GiST: `valid_during`, `recorded_during`
- GiST exclusion: `(assertion_series_id, recorded_during)`

## Out of scope here

LLM extraction, RAG/embeddings/pgvector usage, dependency graph, decision snapshots, frontend, auth, multi-tenancy.
