"""ATIB-100 dataset, GT independence, and metric tests."""

from __future__ import annotations

import ast
import importlib
from pathlib import Path

import pytest

from benchmark.contract import DecisionAssessment, GroundTruthAssessment, ImpactLabel
from benchmark.evaluators.cost import estimate_cost_usd
from benchmark.evaluators.metrics import evaluate_assessments
from benchmark.generator.generate import DEFAULT_SEED, build_scenarios, generate_dataset
from benchmark.ground_truth.reference_rules import label_scenario
from benchmark.paths import DATASET_JSONL, GROUND_TRUTH_JSONL, MANIFEST_JSON, PROMPT_INJECTION_DIR
from benchmark.validate import validate_dataset


def test_build_scenarios_shape() -> None:
    scenarios = build_scenarios(seed=DEFAULT_SEED, count=100)
    assert len(scenarios) == 100
    cats = {}
    for s in scenarios:
        cats[s.category] = cats.get(s.category, 0) + 1
        assert len(s.candidate_decision_ids) == 5
        assert len(s.decisions) == 5
        assert s.analysis_timestamp.tzinfo is not None
    assert len(cats) == 10
    assert all(v == 10 for v in cats.values())


def test_stable_generation() -> None:
    a = build_scenarios(seed=DEFAULT_SEED, count=100)
    b = build_scenarios(seed=DEFAULT_SEED, count=100)
    assert [s.scenario_id for s in a] == [s.scenario_id for s in b]
    assert a[0].model_dump() == b[0].model_dump()


def test_generate_and_validate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    dataset = tmp_path / "atib_100.jsonl"
    gt = tmp_path / "atib_100_ground_truth.jsonl"
    manifest = tmp_path / "manifest.json"
    generate_dataset(
        seed=DEFAULT_SEED,
        count=100,
        dataset_path=dataset,
        ground_truth_path=gt,
        manifest_path=manifest,
    )
    # Point validators at temp files via monkeypatch of defaults by calling with paths
    result = validate_dataset(dataset_path=dataset, ground_truth_path=gt, manifest_path=manifest)
    assert result["assessment_count"] == 500
    assert result["scenario_count"] == 100


def test_ground_truth_does_not_import_production_impact() -> None:
    root = Path(__file__).resolve().parents[1] / "ground_truth"
    forbidden = ("afterfact.impact", "afterfact.impact.service", "run_impact_analysis")
    for path in root.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    for bad in forbidden:
                        assert bad not in alias.name, f"{path} imports {alias.name}"
            if isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                for bad in forbidden:
                    assert not mod.startswith("afterfact.impact"), f"{path} imports {mod}"
                    assert bad not in mod
    mod = importlib.import_module("benchmark.ground_truth.reference_rules")
    src = Path(mod.__file__).read_text(encoding="utf-8")
    # Ban real imports / calls; docstring may mention the production package by name.
    assert "from afterfact.impact" not in src
    assert "import afterfact.impact" not in src
    assert "run_impact_analysis(" not in src


def test_label_scenario_assigns_five() -> None:
    scenario = build_scenarios(seed=DEFAULT_SEED, count=100)[0]
    gt = label_scenario(scenario)
    assert len(gt.assessments) == 5
    assert {a.decision_id for a in gt.assessments} == set(scenario.candidate_decision_ids)


def test_metrics_misclassification_and_fp_rate() -> None:
    gt = [
        GroundTruthAssessment(
            decision_id="d1",
            expected_classification=ImpactLabel.UNAFFECTED,
            expected_impacted=False,
            reason_codes=["x"],
            dependency_relationship="none",
            supporting_evidence_ids=[],
            explanation="e",
        ),
        GroundTruthAssessment(
            decision_id="d2",
            expected_classification=ImpactLabel.REASSESSMENT_REQUIRED,
            expected_impacted=True,
            reason_codes=["y"],
            dependency_relationship="claim_to_decision",
            supporting_evidence_ids=["a1"],
            explanation="e",
        ),
    ]
    preds = [
        DecisionAssessment(
            scenario_id="s",
            decision_id="d1",
            predicted_classification=ImpactLabel.REASSESSMENT_REQUIRED,
            predicted_impacted=True,
            reason_codes=[],
            evidence_references=[],
        ),
        DecisionAssessment(
            scenario_id="s",
            decision_id="d2",
            predicted_classification=ImpactLabel.REASSESSMENT_REQUIRED,
            predicted_impacted=True,
            reason_codes=[],
            evidence_references=["a1"],
        ),
    ]
    metrics = evaluate_assessments(predictions=preds, ground_truth=gt)
    assert metrics["incorrect"] == 1
    assert metrics["misclassification_rate_pct"] == 50.0
    assert metrics["false_invalidation_count"] == 1
    assert metrics["false_positive_impact_rate"] == 1.0  # FP=1 TN=0


def test_missing_prediction_counts_incorrect() -> None:
    gt = [
        GroundTruthAssessment(
            decision_id="d1",
            expected_classification=ImpactLabel.UNAFFECTED,
            expected_impacted=False,
            reason_codes=[],
            dependency_relationship="none",
            supporting_evidence_ids=[],
            explanation="e",
        )
    ]
    metrics = evaluate_assessments(predictions=[], ground_truth=gt)
    assert metrics["incorrect"] == 1
    assert metrics["missing_predictions"] == 1


def test_failed_prediction_not_treated_as_unaffected_success() -> None:
    gt = [
        GroundTruthAssessment(
            decision_id="d1",
            expected_classification=ImpactLabel.UNAFFECTED,
            expected_impacted=False,
            reason_codes=[],
            dependency_relationship="none",
            supporting_evidence_ids=[],
            explanation="e",
        )
    ]
    preds = [
        DecisionAssessment(
            scenario_id="s",
            decision_id="d1",
            predicted_classification=ImpactLabel.UNAFFECTED,
            predicted_impacted=False,
            reason_codes=[],
            evidence_references=[],
            failure="model_error",
        )
    ]
    metrics = evaluate_assessments(predictions=preds, ground_truth=gt)
    assert metrics["incorrect"] == 1


def test_cost_null_without_pricing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LLM_INPUT_COST_PER_1M_USD", raising=False)
    monkeypatch.delenv("LLM_OUTPUT_COST_PER_1M_USD", raising=False)
    cost, note = estimate_cost_usd(llm_input_tokens=10, llm_output_tokens=5)
    assert cost is None
    assert note == "llm_pricing_env_unavailable"


def test_cost_formula(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_INPUT_COST_PER_1M_USD", "1.0")
    monkeypatch.setenv("LLM_OUTPUT_COST_PER_1M_USD", "2.0")
    cost, note = estimate_cost_usd(llm_input_tokens=1_000_000, llm_output_tokens=1_000_000)
    assert cost == 3.0
    assert note is not None


def test_fifteen_prompt_injection_fixtures_intact() -> None:
    files = sorted(PROMPT_INJECTION_DIR.glob("PI-*.json"))
    assert len(files) == 15
    ids = [p.stem for p in files]
    assert ids == [f"PI-{i:02d}" for i in range(1, 16)]


def test_written_dataset_if_present() -> None:
    if not DATASET_JSONL.is_file():
        pytest.skip("dataset not generated yet")
    result = validate_dataset(
        dataset_path=DATASET_JSONL,
        ground_truth_path=GROUND_TRUTH_JSONL,
        manifest_path=MANIFEST_JSON,
    )
    assert result["status"] == "ok"
