# static RAG gets X% of changed-fact decisions wrong; AFTERFACT gets Y%

**AFTERFACT** records what information supported a decision and when the system knew it. When that information changes, it identifies which earlier decisions may need review.

## 60-second skim

**Problem.** Supplier facts and policies can change after a decision. Retrieval systems that return the newest document may fail to reconstruct what was known earlier or identify the decisions that depended on the changed fact.

**Demo.** Add a real capture at `docs/assets/afterfact-demo.gif` before release.

**Results.** Populate only from a reproducible benchmark run. Keep `X`, `Y`, `Z` and `[measured]` placeholders until then.

| Measure | Static RAG | Timestamp-filtered RAG | AFTERFACT |
|---|---:|---:|---:|
| Changed-fact decision error | X% | Z% | Y% |
| Impact precision / recall | [measured] | [measured] | [measured] |
| False invalidation | [measured] | [measured] | [measured] |
| Median / p95 latency | [measured] | [measured] | [measured] |
| Model cost per run | [measured] | [measured] | [measured] |

**Quickstart** (Docker Compose, Git and an API key for the configured extraction model):

```bash
git clone https://github.com/<owner>/afterfact.git
cd afterfact
cp .env.example .env  # add the LLM API key
docker compose up --build
```

Open `http://localhost:5173` and `http://localhost:8000/docs`. Run the benchmark:

```bash
uv run python -m benchmark.cli generate --count 100 --seed 20261220
uv run python -m benchmark.cli validate
uv run python -m benchmark.cli run --mode mock --limit 3
# Live scored run (requires OPENAI_API_KEY + pricing env); do not invent X/Y:
# uv run python -m benchmark.cli run --mode live --full
```

ATIB-100 is a self-authored synthetic benchmark. Its generator, scenarios, ground truth and evaluation methodology are published so results can be reproduced and challenged. Performance metrics are **NOT_RUN** until a complete live `--full` run exists; keep X and Y as placeholders.

Verify these commands in a clean clone before release.

## What it does

1. Parses text-readable synthetic PDFs and JSON fixtures.
2. Makes one structured LLM extraction call per source; validates fields and source spans in code.
3. Compares LLM extraction with a rule-based extractor.
4. Stores valid time separately from recorded time and preserves claim events.
5. Pins evidence and policy versions to each decision.
6. Reconstructs historical state and finds decisions that may need review after a later change.

## Three screens

- **Timeline:** what was valid and when the system recorded it.
- **Decision inspector:** the evidence and rules used by one decision.
- **Impact inbox:** potentially affected decisions, dependency paths and review actions.

## Benchmark, stack and limits

ATIB is a self-authored synthetic benchmark of exactly 100 scenarios. The generator, schema, ground truth and evaluator are published. The three approaches are static RAG, timestamp-filtered RAG and AFTERFACT; `pgvector` is used only by the two RAG baselines. A separate suite contains 15 hand-written prompt-injection cases. Every run records the dataset and code version, model/configuration, token use where available, latency and cost with its pricing reference.

Stack: Python, FastAPI, Pydantic, SQLAlchemy, PostgreSQL, pgvector (baselines only), PyMuPDF, React, TypeScript, Vite, Tailwind, pytest, Playwright and Docker Compose.

The benchmark is not industry-standard or independently curated. It does not establish real-world enterprise performance, authenticate issuers, make legal decisions, execute payments or guarantee exact future LLM replay. AFTERFACT is an engineering project, not a production financial/compliance product.

[Source](https://github.com/<owner>/afterfact) · [Demo](<demo-url>) · [Benchmark](<benchmark-url>)
