# AFTERFACT worklog index

Chronological master index of meaningful Cursor Agent tasks.

- IDs are strictly sequential four-digit numbers (`0001`, `0002`, …).
- Newest entries appear last.
- Do not reuse IDs.
- Do not delete historical entries.
- Each task has its own Markdown file; never append a new task into a previous file.

| ID | Date | Task | Status | Summary | Document |
|---|---|---|---|---|---|
| 0001 | 2026-12-20 | Workspace audit and documentation setup | COMPLETE | Audited empty workspace; established docs governance; installed `.cursor/rules/afterfact.mdc`; no application code written | [0001_workspace_audit_and_documentation_setup.md](0001_workspace_audit_and_documentation_setup.md) |
| 0002 | 2026-12-20 | R1 foundation and Git initialisation | COMPLETE | Git + FastAPI skeleton + PG19/pgvector Compose + Alembic baseline + health endpoints; pytest 6 passed; host port 15432 | [0002_r1_foundation_and_git_initialisation.md](0002_r1_foundation_and_git_initialisation.md) |
| 0003 | 2026-12-20 | R1 source registry and bitemporal claim schema | COMPLETE | Alembic 20261220_0002; four tables; as-of queries; source API; 28 container tests passed | [0003_r1_source_registry_and_temporal_evidence_schema.md](0003_r1_source_registry_and_temporal_evidence_schema.md) |
| 0004 | 2026-12-20 | Policy versioning and immutable decision snapshots | COMPLETE | Alembic 20261220_0003; bank_change_v1; snapshots/replay; 41 tests passed | [0004_policy_versioning_and_decision_snapshots.md](0004_policy_versioning_and_decision_snapshots.md) |
| 0005 | 2026-12-20 | Dependency-aware change impact engine | COMPLETE | dependency_edges view; impact cases/events; 56 tests; false-invalidation suite | [0005_dependency_aware_change_impact_engine.md](0005_dependency_aware_change_impact_engine.md) |
| 0006 | 2026-12-20 | Source ingestion and rule-based extraction | COMPLETE | LocalBlobStore; PyMuPDF; rule candidates; human review; 69 tests; commit `ff51db7` | [0006_source_ingestion_and_rule_based_extraction.md](0006_source_ingestion_and_rule_based_extraction.md) |
| 0007 | 2026-12-20 | Structured LLM extraction and evaluation | COMPLETE | OpenAI structured extract; span verification; 20-case eval; 15 PI; 83 tests; commit `cbae950`; live NOT_RUN | [0007_structured_llm_extraction_and_evaluation.md](0007_structured_llm_extraction_and_evaluation.md) |
| 0008 | 2026-12-20 | Three-screen React application | COMPLETE | apps/web three screens; GET /api/v1/timeline; Vitest 8; backend 85; commit `5c2da21` | [0008_three_screen_react_application.md](0008_three_screen_react_application.md) |
| 0009 | 2026-12-20 | UI contract audit and live verification | COMPLETE | OpenAPI audit, sidebar, UTC labels, seed + 5 live screenshots | [0009_ui_contract_audit_and_live_verification.md](0009_ui_contract_audit_and_live_verification.md) |
| 0010 | 2026-12-20 | ATIB-100 temporal integrity benchmark | COMPLETE | Generator, independent GT, three baselines, mock OK, live NOT_RUN | [0010_atib_temporal_integrity_benchmark.md](0010_atib_temporal_integrity_benchmark.md) |
