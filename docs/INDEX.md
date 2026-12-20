# AFTERFACT documentation index

Central navigation for project specifications, status, decisions and work history.

**Last updated:** 2026-12-20 22:45 IST (Asia/Kolkata)  
*(ATIB-100 docs added in task 0010)*

## Primary specifications

| Document | Role | Path |
|---|---|---|
| Blueprint v1.1 | Primary technical specification | [AFTERFACT_Blueprint_v1.1.md](../AFTERFACT_Blueprint_v1.1.md) |
| README v1.1 | Public presentation specification | [AFTERFACT_README_v1.1.md](../AFTERFACT_README_v1.1.md) |
| Cursor Rules v1.1 (source) | Starting engineering-policy document | [AFTERFACT_Cursor_Rules_v1.1.mdc](../AFTERFACT_Cursor_Rules_v1.1.mdc) |
| Active Cursor rules | Always-apply project rules (installed) | [.cursor/rules/afterfact.mdc](../.cursor/rules/afterfact.mdc) |

## Project status and decisions

| Document | Purpose | Path |
|---|---|---|
| Project state | Current source of truth for progress | [PROJECT_STATE.md](PROJECT_STATE.md) |
| Technical decisions | Append-only decision log | [DECISIONS.md](DECISIONS.md) |

## Worklog

| Document | Purpose | Path |
|---|---|---|
| Worklog index | Chronological master index of Cursor tasks | [WORKLOG/INDEX.md](WORKLOG/INDEX.md) |
| Worklog template | Required structure for each task record | [templates/WORKLOG_TEMPLATE.md](templates/WORKLOG_TEMPLATE.md) |

## Development

| Document | Purpose | Path |
|---|---|---|
| Development setup | Windows 11 PowerShell local run instructions | [development-setup.md](development-setup.md) |
| Temporal data model | Source registry + bitemporal claim semantics | [TEMPORAL_DATA_MODEL.md](TEMPORAL_DATA_MODEL.md) |
| Decision snapshot model | Policies, snapshots, reconstruction, replay | [DECISION_SNAPSHOT_MODEL.md](DECISION_SNAPSHOT_MODEL.md) |
| Dependency model | Typed edges from FKs / evidence (R2 impact) | [DEPENDENCY_MODEL.md](DEPENDENCY_MODEL.md) |
| Impact analysis | Triggers, classifications, case lifecycle, APIs | [IMPACT_ANALYSIS.md](IMPACT_ANALYSIS.md) |
| Source ingestion | PDF upload, LocalBlobStore, rule candidates, review | [SOURCE_INGESTION.md](SOURCE_INGESTION.md) |
| LLM extraction | Structured OpenAI extract, span verification, metrics | [LLM_EXTRACTION.md](LLM_EXTRACTION.md) |
| Extraction evaluation | Rule vs LLM methodology and dataset | [EXTRACTION_EVALUATION.md](EXTRACTION_EVALUATION.md) |
| Frontend architecture | React three-screen app structure | [FRONTEND_ARCHITECTURE.md](FRONTEND_ARCHITECTURE.md) |
| UI API mapping | Screen ↔ endpoint contracts (OpenAPI-audited) | [UI_API_MAPPING.md](UI_API_MAPPING.md) |
| UI live verification | Seeded workflow + screenshot evidence | [UI_LIVE_VERIFICATION.md](UI_LIVE_VERIFICATION.md) |
| ATIB-100 benchmark | Temporal integrity benchmark methodology | [ATIB_BENCHMARK.md](ATIB_BENCHMARK.md) |
| ATIB-100 dataset | Generator, seed, checksums, ground truth | [ATIB_DATASET.md](ATIB_DATASET.md) |
| ATIB-100 results | Live scored results or NOT_RUN | [ATIB_RESULTS.md](ATIB_RESULTS.md) |

## Planned documentation (not yet created)

Per Blueprint §20, these technical docs are expected during implementation:

- `docs/architecture.md`
- `docs/temporal-semantics.md`
- `docs/security.md`
- `docs/demo-script.md`
- `docs/assets/afterfact-demo.gif` (README demo capture)

Update this index when new documentation categories are added.
