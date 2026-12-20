# Task 0010 — ATIB-100 temporal integrity benchmark

## 1. Request

Build a reproducible, independently labelled ATIB-100 benchmark comparing static RAG, timestamp-filtered RAG, and AFTERFACT on exactly 100 synthetic scenarios × 5 candidate decisions (500 assessments).

## 2. Objective

Ship generator, independent ground truth, three comparable baselines, metrics/cost/latency recording, CLI, documentation, and honest NOT_RUN status until a full live run exists. Preserve the 15 Task 0007 prompt-injection cases separately.

## 3. Starting state

- HEAD: `da0d21b` (docs after Task 0009 feat `5b2ebfc`); `main` clean and synced.
- Impact analysis, decision snapshots, LLM extraction, three-screen UI existed.
- No ATIB-100 dataset/RAG baselines/CLI.

## 4. Planned work

As recorded at task open: generator, independent GT, three approaches, dedicated benchmark DB, evaluators, CLI, docs, tests, commit.

## 5. Execution log

| Time (IST) | Checkpoint |
|---|---|
| 2026-12-20 ~22:22 | Worklog opened; Git checkpoint clean at `da0d21b`. |
| 2026-12-20 ~22:45 | Generator + GT + baselines + CLI + docs; mock limit-3 green for AFTERFACT. |
| 2026-12-20 ~22:50 | Compose pytest 85; benchmark pytest 17; live NOT_RUN. |

## 6. Files created

| Path | Purpose |
|---|---|
| `benchmark/` package tree | Generator, GT, baselines, retrieval, evaluators, CLI, tests |
| `benchmark/datasets/atib_100.jsonl` | 100 scenarios |
| `benchmark/ground_truth/atib_100_ground_truth.jsonl` | 500 assessments |
| `benchmark/datasets/manifest.json` | Version/seed/checksums |
| `docs/ATIB_BENCHMARK.md` | Methodology |
| `docs/ATIB_DATASET.md` | Dataset docs |
| `docs/ATIB_RESULTS.md` | NOT_RUN results record |
| `docs/WORKLOG/0010_*.md` | This worklog |

## 7. Files modified

| Path | Modification |
|---|---|
| `pyproject.toml` | pytest paths for `benchmark/tests` |
| `.env.example` | Embedding + benchmark DB env vars |
| `AFTERFACT_README_v1.1.md` | ATIB CLI + synthetic declaration; X/Y kept |
| `docs/INDEX.md`, `PROJECT_STATE.md`, `DECISIONS.md`, `WORKLOG/INDEX.md` | Task 0010 |

## 8. Files deleted or moved

None.

## 9. Commands and tools

```text
python -m benchmark.cli generate --count 100 --seed 20261220
python -m benchmark.cli validate
python -m pytest benchmark/tests -q
python -m benchmark.cli run --mode mock --limit 3
docker compose run --rm api pytest apps/api/tests -q
```

## 10. Tests and verification

| Suite | Result |
|---|---|
| `benchmark/tests` | **17 passed** |
| Compose `apps/api/tests` | **85 passed** |
| Dataset validate | 100 / 500 / 10×10 OK |
| Mock run (non-scoring) | AFTERFACT 0 incorrect / exact-match 1.0 on 3 scenarios |
| Live `--full` | **NOT_RUN** |

Dataset checksums (seed 20261220):

- `atib_100.jsonl`: `d62f72b72f2863380e5ab1ac909d2b602c441c0be0457c4209308083d284694e`
- `atib_100_ground_truth.jsonl`: `29631f9b74e48c795ec9bc746c39c03eb8efd2d9b58b437333dc5d2eeef21b17`

## 11. Problems encountered

- pgvector upsert with NULL embedding parameter typing — fixed with separate SQL paths.
- Source type / evidence_order / append-only impact deletes — fixed for benchmark DB materialisation (`other`, order≥1, `session_replication_role` on benchmark DB only).

## 12. Outstanding work

- Live scored ATIB `--mode live --full` when API key + pricing configured.
- Optional labelled retrieval recall@k.

## 13. Final result

ATIB-100 framework complete: independent GT, three baselines behind one contract, dedicated `afterfact_benchmark` + `baseline_rag`, CLI, docs, tests. Public X/Y unchanged. 15 PI fixtures intact.

## 14. Final status

COMPLETE — commit `f2ecaf3`

## 15. Next recommended task

Live ATIB full run (explicit) or Week 6 release polish — do not start automatically.
