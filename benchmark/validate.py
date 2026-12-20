"""Dataset and ground-truth validation for ATIB-100."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from benchmark.contract import ImpactLabel
from benchmark.generator.models import CATEGORIES, Scenario
from benchmark.paths import DATASET_JSONL, GROUND_TRUTH_JSONL, MANIFEST_JSON


class DatasetValidationError(ValueError):
    """Raised when ATIB dataset invariants are violated."""


def _load_jsonl(path: Path) -> list[dict]:
    rows: list[dict] = []
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _require_aware(ts: str | datetime, ctx: str) -> None:
    if isinstance(ts, str):
        value = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    else:
        value = ts
    if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
        raise DatasetValidationError(f"naive timestamp at {ctx}: {ts!r}")


def validate_dataset(
    *,
    dataset_path: Path = DATASET_JSONL,
    ground_truth_path: Path = GROUND_TRUTH_JSONL,
    manifest_path: Path = MANIFEST_JSON,
) -> dict[str, int | str]:
    if not dataset_path.is_file():
        raise DatasetValidationError(f"missing dataset: {dataset_path}")
    if not ground_truth_path.is_file():
        raise DatasetValidationError(f"missing ground truth: {ground_truth_path}")
    if not manifest_path.is_file():
        raise DatasetValidationError(f"missing manifest: {manifest_path}")

    scenarios_raw = _load_jsonl(dataset_path)
    gt_raw = _load_jsonl(ground_truth_path)
    if len(scenarios_raw) != 100:
        raise DatasetValidationError(f"expected 100 scenarios, got {len(scenarios_raw)}")
    if len(gt_raw) != 100:
        raise DatasetValidationError(f"expected 100 GT rows, got {len(gt_raw)}")

    scenarios = [Scenario.model_validate(row) for row in scenarios_raw]
    gt_by_id = {row["scenario_id"]: row for row in gt_raw}

    category_counts: dict[str, int] = {c: 0 for c in CATEGORIES}
    assessment_count = 0
    valid_labels = {m.value for m in ImpactLabel}

    for scenario in scenarios:
        category_counts[scenario.category] = category_counts.get(scenario.category, 0) + 1
        _require_aware(scenario.analysis_timestamp, f"{scenario.scenario_id}.analysis_timestamp")
        assertion_ids = {a.assertion_id for a in scenario.assertions}
        source_version_ids = {s.source_version_id for s in scenario.sources}
        decision_ids = {d.decision_id for d in scenario.decisions}
        policy_ids = {p.policy_version_id for p in scenario.policies}

        if len(scenario.candidate_decision_ids) != 5:
            raise DatasetValidationError(f"{scenario.scenario_id}: need 5 candidates")
        for did in scenario.candidate_decision_ids:
            if did not in decision_ids:
                raise DatasetValidationError(f"{scenario.scenario_id}: unknown decision {did}")

        for assertion in scenario.assertions:
            _require_aware(assertion.valid_from, f"{assertion.assertion_id}.valid_from")
            _require_aware(assertion.recorded_at, f"{assertion.assertion_id}.recorded_at")
            if assertion.source_version_id not in source_version_ids:
                raise DatasetValidationError(
                    f"{scenario.scenario_id}: assertion source missing {assertion.source_version_id}"
                )

        for decision in scenario.decisions:
            _require_aware(decision.valid_at, f"{decision.decision_id}.valid_at")
            _require_aware(decision.known_at, f"{decision.decision_id}.known_at")
            _require_aware(decision.decision_time, f"{decision.decision_id}.decision_time")
            if decision.policy_version_id not in policy_ids:
                raise DatasetValidationError(
                    f"{scenario.scenario_id}: decision policy missing {decision.policy_version_id}"
                )
            for eid in decision.evidence_assertion_ids:
                if eid not in assertion_ids:
                    raise DatasetValidationError(
                        f"{scenario.scenario_id}: evidence ref missing {eid}"
                    )

        gt = gt_by_id.get(scenario.scenario_id)
        if gt is None:
            raise DatasetValidationError(f"missing GT for {scenario.scenario_id}")
        assessments = gt["assessments"]
        if len(assessments) != 5:
            raise DatasetValidationError(f"{scenario.scenario_id}: GT needs 5 assessments")
        gt_ids = {a["decision_id"] for a in assessments}
        if gt_ids != set(scenario.candidate_decision_ids):
            raise DatasetValidationError(f"{scenario.scenario_id}: GT decision set mismatch")
        for assessment in assessments:
            if assessment["expected_classification"] not in valid_labels:
                raise DatasetValidationError(
                    f"{scenario.scenario_id}: invalid label {assessment['expected_classification']}"
                )
            assessment_count += 1

    for category in CATEGORIES:
        if category_counts.get(category, 0) != 10:
            raise DatasetValidationError(
                f"category {category} count={category_counts.get(category)} expected 10"
            )
    if assessment_count != 500:
        raise DatasetValidationError(f"expected 500 assessments, got {assessment_count}")

    return {
        "scenario_count": 100,
        "assessment_count": 500,
        "categories": 10,
        "status": "ok",
    }
