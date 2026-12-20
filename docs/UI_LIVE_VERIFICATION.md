# UI live verification record (Task 0009)

## Seed

```text
docker compose run --rm -e SEED_API_BASE=http://api:8000 api python scripts/seed_ui_demo.py
```

Synthetic subject: `supplier:ui-demo` (see `docs/assets/ui/seed_report.json`).

## Workflows demonstrated against live API

| # | Workflow | Evidence |
|---|---|---|
| 1 | Open evidence timeline | `01_evidence_timeline.png` + `GET /api/v1/timeline?subject=supplier:ui-demo` → 21 events |
| 2 | Inspect historical decision | `02_decision_inspector.png` |
| 3 | Reconstruct original evidence | `03_decision_reconstruction.png`; API `integrity_ok: true` |
| 4 | Deterministic replay | `04_decision_replay.png`; API `matches_original: true`, `original_decision_preserved: true` |
| 5 | Open impact case | `05_impact_inbox.png` |
| 6 | Review action | `POST …/events` `review_started` → status persisted `review_started` |
| 7 | Refresh / persist | Re-GET case shows `opened` then `review_started` events |

## Limitations / unfinished

- No public HTTP claim-assertion create API; seed uses internal assertion helpers + HTTP for policies/decisions/impact.
- Playwright e2e smoke against Vite may need a long-lived host process; screenshots used Compose nginx `web`.
- IDE embedded browser cannot always reach host `127.0.0.1` (ERR_CONNECTION_REFUSED); host Playwright succeeded.
- Demo decision outcome is `REVIEW_REQUIRED` (verification value `YES` does not match proposed bank reference) — intentional synthetic edge, not a UI bug.
