# UI live verification assets (Task 0009)

Genuine screenshots captured from the running Compose `web` service (`http://127.0.0.1:5173`) against the live FastAPI API with synthetic seed data.

| File | Workflow |
|---|---|
| `01_evidence_timeline.png` | Timeline filtered to `supplier:ui-demo` with explicit UTC temporal labels |
| `02_decision_inspector.png` | Historical decision detail + evidence + rule_results |
| `03_decision_reconstruction.png` | Reconstruction panel (integrity verified) |
| `04_decision_replay.png` | Deterministic replay result |
| `05_impact_inbox.png` | Impact case after `review_started` |
| `seed_report.json` | Synthetic seed IDs (labelled non-production) |

Capture command: `node apps/web/e2e/capture_live_screens.mjs` (API + web must be up).

These are **not** static mockups.
