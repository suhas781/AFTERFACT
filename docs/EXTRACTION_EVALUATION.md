# Extraction evaluation (rule-based vs LLM)

**Dataset:** `benchmark/extraction_eval/dataset_v1.json` (`extraction_eval_v1`, 20 cases)  
**Not** the ATIB 100-scenario benchmark.

## Methodology

Both extractors receive identical `source_text` (single synthetic page).

| Approach | Implementation |
|---|---|
| Rule-based | `rule_based_supplier_v1` regex key-value extractor |
| LLM | Structured OpenAI JSON + server span verification |

Ground truth lists exact values for present fields, plus `expected_missing_fields` and `expected_ambiguous_fields`.

### Missing-field counting

A field scores as correctly missing when ground truth omits it (or lists it under `expected_missing_fields`) and the predictor returns status `missing`. Extracting a value for a missing field counts as an unsupported extraction (false positive).

### Ambiguity

Conflicting labels require status `ambiguous`. Silently picking one value fails the case for that field.

### Metrics

- Exact-match rate across the four fields
- Precision / recall / F1 over extracted values vs ground-truth values
- Missing-detection and ambiguity-detection counts
- Unsupported-field rate

## Commands

```powershell
# Deterministic mock-aligned LLM comparison (no API spend)
python scripts/run_extraction_eval.py

# Live OpenAI (requires OPENAI_API_KEY)
python scripts/run_extraction_eval.py --live
```

## Results (Task 0007)

| Mode | mean exact-match | precision | recall | F1 | Status |
|---|---|---|---|---|---|
| Rule-based | 0.90 | 0.90 | 0.833 | 0.85 | Measured |
| LLM mock (GT-aligned) | 0.975 | 0.90 | 0.875 | 0.886 | Contract check only |
| LLM live OpenAI | — | — | — | — | **NOT_RUN** (`OPENAI_API_KEY` absent) |

Do not insert fictional live scores. Mock-aligned LLM scores prove the evaluator, not live model quality.

## Failure analysis

Document concrete failures from actual runs in the Task 0007 worklog and `benchmark/extraction_eval/results_latest.json` when generated.
