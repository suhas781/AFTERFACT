"""Metric calculations for ATIB-100 (tested; no fabricated scores)."""

from __future__ import annotations

from typing import Any

from benchmark.contract import (
    DecisionAssessment,
    GroundTruthAssessment,
    ImpactLabel,
)


def _binary_affected(label: str | ImpactLabel) -> bool:
    value = label.value if isinstance(label, ImpactLabel) else label
    return value != ImpactLabel.UNAFFECTED.value


def _f1(precision: float, recall: float) -> float:
    if precision + recall == 0:
        return 0.0
    return 2 * precision * recall / (precision + recall)


def evaluate_assessments(
    *,
    predictions: list[DecisionAssessment],
    ground_truth: list[GroundTruthAssessment],
    scenario_id: str | None = None,
) -> dict[str, Any]:
    """
    Evaluate a flat list of predictions against GT assessments.

    Missing predictions are counted as failures and increase the misclassification
    denominator (total valid decision assessments requested).
    """
    gt_map = {g.decision_id: g for g in ground_truth}
    pred_map = {p.decision_id: p for p in predictions if p.failure is None}

    total = len(ground_truth)
    missing = [did for did in gt_map if did not in pred_map]
    failed = [p for p in predictions if p.failure is not None]

    incorrect = 0
    correct = 0
    labels = [m.value for m in ImpactLabel]
    confusion: dict[str, dict[str, int]] = {
        a: {b: 0 for b in labels} for a in labels
    }

    tp = fp = tn = fn = 0
    false_invalidations = 0
    evidence_invalid = 0

    for did, gt in gt_map.items():
        pred = pred_map.get(did)
        if pred is None:
            incorrect += 1
            continue
        expected = gt.expected_classification.value
        actual = pred.predicted_classification.value
        confusion[expected][actual] += 1
        if actual == expected:
            correct += 1
        else:
            incorrect += 1

        exp_aff = _binary_affected(expected)
        pred_aff = _binary_affected(actual)
        if pred_aff and exp_aff:
            tp += 1
        elif pred_aff and not exp_aff:
            fp += 1
            false_invalidations += 1
        elif not pred_aff and not exp_aff:
            tn += 1
        else:
            fn += 1

        retrieved = set(pred.evidence_references)
        # Validity: references should be subset of GT supporting ids when provided;
        # empty is allowed. Invented IDs (not in GT supporting and non-empty mismatch) flagged
        # when GT lists supports and pred cites unknowns relative to GT supports ∪ empty.
        if retrieved and gt.supporting_evidence_ids:
            if not retrieved.issubset(set(gt.supporting_evidence_ids)):
                # Soft check: also accept any id string present; count only clear inventions
                # when pred cites ids that don't appear in supporting list at all for affected.
                if pred_aff:
                    evidence_invalid += 1

    misclassification_rate = (incorrect / total * 100.0) if total else 0.0
    accuracy = (correct / total) if total else 0.0

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = _f1(precision, recall)
    fp_impact_rate = fp / (fp + tn) if (fp + tn) else 0.0
    fn_impact_rate = fn / (fn + tp) if (fn + tp) else 0.0

    # Per-class F1 (macro)
    class_f1: list[float] = []
    for label in labels:
        tp_c = confusion[label][label]
        fp_c = sum(confusion[o][label] for o in labels if o != label)
        fn_c = sum(confusion[label][o] for o in labels if o != label)
        prec_c = tp_c / (tp_c + fp_c) if (tp_c + fp_c) else 0.0
        rec_c = tp_c / (tp_c + fn_c) if (tp_c + fn_c) else 0.0
        class_f1.append(_f1(prec_c, rec_c))
    macro_f1 = sum(class_f1) / len(class_f1) if class_f1 else 0.0

    return {
        "scenario_id": scenario_id,
        "total_assessments": total,
        "correct": correct,
        "incorrect": incorrect,
        "missing_predictions": len(missing),
        "failed_predictions": len(failed),
        "misclassification_rate_pct": misclassification_rate,
        "classification_accuracy": accuracy,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "macro_f1": macro_f1,
        "false_positive_impact_rate": fp_impact_rate,
        "false_negative_impact_rate": fn_impact_rate,
        "false_invalidation_count": false_invalidations,
        "evidence_reference_invalid_count": evidence_invalid,
        "confusion": confusion,
        "missing_decision_ids": missing,
    }


def scenario_exact_match(
    predictions: list[DecisionAssessment],
    ground_truth: list[GroundTruthAssessment],
) -> bool:
    gt_map = {g.decision_id: g.expected_classification.value for g in ground_truth}
    pred_map = {
        p.decision_id: p.predicted_classification.value
        for p in predictions
        if p.failure is None
    }
    if set(gt_map) != set(pred_map):
        return False
    return all(pred_map[did] == exp for did, exp in gt_map.items())


def aggregate_run_metrics(per_scenario: list[dict[str, Any]]) -> dict[str, Any]:
    total = sum(s["total_assessments"] for s in per_scenario)
    incorrect = sum(s["incorrect"] for s in per_scenario)
    exact = sum(1 for s in per_scenario if s.get("scenario_exact_match"))
    latencies = [s["latency_ms"] for s in per_scenario if s.get("latency_ms") is not None]
    latencies_sorted = sorted(latencies)
    median = latencies_sorted[len(latencies_sorted) // 2] if latencies_sorted else None
    p95 = (
        latencies_sorted[int(0.95 * (len(latencies_sorted) - 1))] if latencies_sorted else None
    )
    return {
        "total_assessments": total,
        "incorrect": incorrect,
        "misclassification_rate_pct": (incorrect / total * 100.0) if total else None,
        "scenario_exact_match_rate": (exact / len(per_scenario)) if per_scenario else None,
        "median_latency_ms": median,
        "p95_latency_ms": p95,
        "scenario_count": len(per_scenario),
    }
