# ATIB-100 results

## Status: NOT_RUN

No complete live scored run (`python -m benchmark.cli run --mode live --full`) has been executed with recorded provider metrics.

Public README placeholders remain:

`static RAG gets X% of changed-fact decisions wrong; AFTERFACT gets Y%`

## Next command

With Docker Postgres available, `OPENAI_API_KEY`, and pricing env vars set:

```bash
# Ensure BENCHMARK_DATABASE_URL points at afterfact_benchmark (not the app DB)
uv run python -m benchmark.cli run --mode live --full
```

Then publish X/Y only from that run’s `benchmark/results/<run_id>/summary.json`.

## Mock / smoke

Mock contract runs are **non-scoring** and must not populate public metrics. Live `--limit 3` smoke tests are also non-scoring unless explicitly documented otherwise; only `--mode live --full` is scoring.
