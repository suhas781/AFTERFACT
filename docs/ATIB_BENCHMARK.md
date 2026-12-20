# ATIB-100 — AFTERFACT Temporal Integrity Benchmark

**Status:** Implemented (Task 0010). Live scored run: **NOT_RUN**.

## Objective

Compare three complete system approaches on how reliably they identify historical decisions affected by changed evidence:

1. Static RAG (pgvector, no temporal retrieval filters)
2. Timestamp-filtered RAG (pgvector with historical + current temporal views)
3. AFTERFACT (bitemporal + dependency-aware impact analysis; no vectors)

## Self-authored synthetic-data declaration

ATIB-100 is a **self-authored synthetic benchmark**. Its generator, scenarios, ground truth and evaluation methodology are published so results can be reproduced and challenged. It is **not** an independently validated industry benchmark and is **not** claimed to represent all real-world enterprises.

## Dataset structure

- Exactly **100** scenarios
- Exactly **10** categories × **10** scenarios
- Exactly **5** candidate decisions per scenario
- Exactly **500** labelled decision assessments
- Generator version: `atib-generator-1.0.0`
- Dataset version: `atib-100-v1`
- Default seed: `20261220`

See [ATIB_DATASET.md](ATIB_DATASET.md) for checksums and construction rules.

## Ten scenario categories

1. Direct assertion correction
2. Valid-time non-overlap
3. Late-arriving evidence
4. Unused or unrelated evidence
5. Conflicting sources
6. Supersession, retraction and expiry
7. Future-only policy changes
8. Retrospective policy changes
9. Multi-decision impact
10. Temporal boundaries and incomplete evidence

## Ground-truth methodology

Ground truth is produced by `benchmark/ground_truth/reference_rules.py`, an **independent** reference classifier that must not import the production impact-analysis service. Tests assert import isolation via AST.

Labels use the shared vocabulary: `unaffected`, `informational`, `review_suggested`, `reassessment_required`, `blocked_pending_verification`.

## Approach architectures

### Static RAG

Index scenario evidence chunks in `baseline_rag.evidence_chunks` (dedicated `afterfact_benchmark` DB). Retrieve by embedding similarity **without** valid-time or recorded-time filters. Shared structured adjudication prompt/model/top-k.

### Timestamp-filtered RAG

Same corpus, embeddings, model, prompt, top-k, temperature, and schema. For each candidate decision, retrieve:

1. **Historical evidence** — recorded by `known_at`, valid at `valid_at`
2. **Current evidence** — recorded by analysis timestamp, valid at `valid_at`

Both views are labelled in the adjudication prompt so late corrections remain visible.

### AFTERFACT

Materialises the scenario into the benchmark DB and calls production `run_impact_analysis`. No pgvector. No LLM adjudication. Candidates without an impact case after successful analysis are `unaffected`.

## Fairness limitations

The benchmark compares **complete system approaches**. It does not isolate every component (chunking, embedding model, prompt wording, etc.). Observed differences must not be claimed as universal proof that one algorithm is superior in all settings. RAG baselines share configuration; the intended retrieval difference is temporal filtering.

## Metrics

Primary: decision-level misclassification rate over 500 assessments.

Secondary: accuracy, precision, recall, F1, macro F1, false-positive impact rate, false-negative impact rate, false invalidation count, scenario exact-match rate, evidence-reference validity, retrieval recall@k (when labelled), latency median/p95, cost per scenario / total.

Failed model calls are recorded as failures — never silently converted to `unaffected` successes.

## Cost and latency

Pricing is read only from:

- `LLM_INPUT_COST_PER_1M_USD`
- `LLM_OUTPUT_COST_PER_1M_USD`
- `OPENAI_EMBEDDING_COST_PER_1M_USD`

Missing tokens or pricing → `cost = null`. Indexing cost is reported separately from per-scenario inference. AFTERFACT reports latency only (no LLM/embedding cost in this benchmark).

## Reproducibility

```bash
uv run python -m benchmark.cli generate --count 100 --seed 20261220
uv run python -m benchmark.cli validate
uv run python -m benchmark.cli run --mode mock --limit 3
uv run python -m benchmark.cli run --mode live --limit 3
uv run python -m benchmark.cli run --mode live --full
```

Use `BENCHMARK_DATABASE_URL` (default derives `afterfact_benchmark` from `DATABASE_URL`). Do not seed destructively against the development database.

## Known limitations

- Live RAG requires `OPENAI_API_KEY` and explicit `--full` for scoring.
- Mock runs are **non-scoring**.
- Embedding cache keys use content hash + model + dimensions; repeated runs may reuse stored vectors in `baseline_rag.evidence_chunks`.
- Retrieval recall@k requires labelled relevance judgements (optional; reported NOT_RUN until labelled).

## Results

See [ATIB_RESULTS.md](ATIB_RESULTS.md).
