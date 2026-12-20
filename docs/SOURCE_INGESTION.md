# AFTERFACT source ingestion and rule-based extraction

**Status:** Implemented in Task 0006 (Alembic `20261220_0005`)  
**Related:** [TEMPORAL_DATA_MODEL.md](TEMPORAL_DATA_MODEL.md)

## Upload sequence

1. Confirm logical `source_documents` row exists.
2. Validate PDF magic bytes, size (≤ 15 MiB), and open with PyMuPDF.
3. Reject encrypted, malformed, empty, >100 pages, or zero-extractable-text PDFs.
4. Compute SHA-256 of uploaded bytes.
5. Lock the source document; assign next `version_number` (client cannot choose).
6. Idempotency: same `source_id` + `content_sha256` reuses the existing version/extraction (no second version).
7. Persist bytes via `LocalBlobStore` (temp file → rename).
8. Insert immutable `source_versions` with opaque `storage_uri` (`local:{key}`).
9. Persist `source_extractions` + `source_extraction_pages`.
10. Run deterministic rule extractor → `extraction_candidates`.
11. On any DB failure after blob save: rollback and delete the blob.

## Storage layout

- Root: `SOURCE_STORAGE_ROOT` (Compose: `/data/sources`, volume `afterfact_source_data`).
- Keys: 32-char hex UUID only; path `{root}/{ab}/{cd}/{key}`.
- Uploaded filenames are never used as filesystem paths.
- APIs return `storage_key`, never host paths.

### Crash window

If the process crashes after a successful rename and before commit, an orphan blob may remain without a DB row. v1.1 does not implement an outbox or sweeper.

## PDF parsing

- Library: **PyMuPDF `1.25.5`** (`import fitz`).
- Digitally readable text only; **no OCR**.
- Line endings normalised to `\n`.
- Per page: one-based page number, text, character count, SHA-256 of normalised text.

## Rule-based extraction

Extractor: `rule_based_supplier_v1` / `1.0.0`.

| Field | Pattern (summary) | Predicate |
|---|---|---|
| Supplier ID | `Supplier ID: SUP-###` | `supplier_id` |
| Bank Reference | `Bank Reference: BANK-REF-…` | `bank_reference` |
| Effective At | `Effective At: <token>` (ISO validated) | `effective_at` (+ drives `valid_during`) |
| Independent Verification | `YES` / `NO` | `bank_reference_independent_verification` |

- Missing fields are listed; values are never invented.
- Duplicate identical matches → `duplicate_fields`.
- Contradictory values → `conflicting_fields` / `succeeded_with_ambiguity`.
- Malformed timestamps → `malformed_fields`.
- Prompt-injection-like strings are ordinary text unless they match a field rule.

Candidates are **not** claim assertions until human acceptance.

## Candidate review

`POST /api/v1/extraction-candidates/{id}/review` with `accept` | `reject`.

- One final review per candidate (unique constraint).
- Accept → new assertion series via `create_initial_assertion` (no auto-supersede).
- Reject → review row only; no assertion.
- Acceptance means ledger admission of the extracted claim, not document authenticity.
- Conflicting sources may both be accepted as separate series.

## API examples

```http
POST /api/v1/sources/{source_id}/upload
Content-Type: multipart/form-data
file=<pdf>

GET /api/v1/source-versions/{version_id}/extraction

POST /api/v1/extraction-candidates/{candidate_id}/review
{"decision":"accept","reviewer_reference":"reviewer-1"}
```

## Security

- Path traversal filenames ignored for storage.
- Non-PDF / spoofed extensions rejected by magic + PyMuPDF open.
- Oversized / encrypted / empty-text rejected with structured error codes.
- No filesystem paths or credentials in error responses.

## Supported / unsupported

| Supported | Unsupported |
|---|---|
| Text-readable PDFs | OCR / scanned-only PDFs |
| Local filesystem blobs | Cloud object stores |
| Rule-based candidates | LLM extraction (later task) |
