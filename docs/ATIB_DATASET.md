# ATIB-100 dataset

## Generator

- Module: `benchmark/generator/generate.py`
- Version: `atib-generator-1.0.0`
- Seed (default): `20261220`
- IDs: UUID5 over fixed namespace + `scenario_id:role`

```bash
uv run python -m benchmark.cli generate --count 100 --seed 20261220
```

## Artefacts

| Path | Role |
|---|---|
| `benchmark/datasets/atib_100.jsonl` | 100 scenarios |
| `benchmark/ground_truth/atib_100_ground_truth.jsonl` | 500 assessments |
| `benchmark/datasets/manifest.json` | Version, seed, checksums |

## Checksums

Recorded in `benchmark/datasets/manifest.json` under `sha256` after each generate. Re-validate with:

```bash
uv run python -m benchmark.cli validate
```

## Ground truth

Produced by `benchmark/ground_truth/reference_rules.py` **without** calling production impact analysis. Each assessment includes expected classification, impacted boolean, reason codes, dependency relationship, supporting evidence IDs, and explanation.

## Scenario fields

Each scenario includes: `scenario_id`, `category`, `description`, `construction_rule`, sources, assertion history, decision snapshots, policy history, changed-fact event, `analysis_timestamp`, five candidate decision IDs. All timestamps are timezone-aware UTC. All entities are synthetic.
