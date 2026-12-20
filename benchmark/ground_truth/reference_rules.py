"""
Independent reference classifier for ATIB-100 ground truth.

This module intentionally does NOT import the production impact-analysis
package or service. Rules mirror the published temporal/dependency semantics
described in docs/IMPACT_ANALYSIS.md and docs/ATIB_BENCHMARK.md.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from benchmark.contract import (
    GroundTruthAssessment,
    GroundTruthRecord,
    ImpactLabel,
    impacted_from_label,
)
from benchmark.generator.models import AssertionRecord, DecisionRecord, Scenario


def _aware(ts: datetime) -> datetime:
    if ts.tzinfo is None or ts.tzinfo.utcoffset(ts) is None:
        msg = f"naive timestamp rejected: {ts!r}"
        raise ValueError(msg)
    return ts


def _range_contains(valid_from: datetime, valid_to: datetime | None, point: datetime) -> bool:
    """Closed-open [from, to) containment."""
    vf, pt = _aware(valid_from), _aware(point)
    if pt < vf:
        return False
    if valid_to is None:
        return True
    return pt < _aware(valid_to)


def _ranges_overlap(
    a_from: datetime,
    a_to: datetime | None,
    b_from: datetime,
    b_to: datetime | None,
) -> bool:
    """Closed-open interval overlap."""
    a_f, b_f = _aware(a_from), _aware(b_from)
    a_end = _aware(a_to) if a_to is not None else None
    b_end = _aware(b_to) if b_to is not None else None
    if a_end is not None and b_f >= a_end:
        return False
    if b_end is not None and a_f >= b_end:
        return False
    return True


def _assertion_map(scenario: Scenario) -> dict[str, AssertionRecord]:
    return {a.assertion_id: a for a in scenario.assertions}


def _decision_map(scenario: Scenario) -> dict[str, DecisionRecord]:
    return {d.decision_id: d for d in scenario.decisions}


def _uses_assertion(decision: DecisionRecord, assertion_id: str) -> bool:
    return assertion_id in decision.evidence_assertion_ids


def _classify_assertion_change(
    *,
    trigger_type: str,
    decision: DecisionRecord,
    depended: AssertionRecord,
    trigger: AssertionRecord,
) -> tuple[ImpactLabel, list[str], str]:
    if not _uses_assertion(decision, depended.assertion_id):
        return (
            ImpactLabel.UNAFFECTED,
            ["unused_evidence"],
            "none",
        )
    if not _range_contains(depended.valid_from, depended.valid_to, decision.valid_at):
        return ImpactLabel.UNAFFECTED, ["valid_time_non_overlap"], "claim_to_decision"

    if _aware(trigger.recorded_at) <= _aware(decision.known_at):
        return (
            ImpactLabel.INFORMATIONAL,
            ["change_not_after_decision_known_at"],
            "claim_to_decision",
        )

    if trigger_type == "assertion_retraction":
        return (
            ImpactLabel.REASSESSMENT_REQUIRED,
            ["retracted_assertion_used_by_decision"],
            "claim_to_decision",
        )
    if trigger_type in {"assertion_correction", "assertion_supersession"}:
        return (
            ImpactLabel.REASSESSMENT_REQUIRED,
            ["superseding_or_correcting_assertion_used_by_decision"],
            "claim_to_decision",
        )
    return (
        ImpactLabel.BLOCKED_PENDING_VERIFICATION,
        ["unclassified_assertion_change"],
        "claim_to_decision",
    )


def _classify_conflict(
    *,
    decision: DecisionRecord,
    depended: AssertionRecord,
    conflicting: AssertionRecord,
) -> tuple[ImpactLabel, list[str], str]:
    if not _uses_assertion(decision, depended.assertion_id):
        return ImpactLabel.UNAFFECTED, ["unused_evidence"], "none"
    if depended.subject_key != conflicting.subject_key:
        return ImpactLabel.UNAFFECTED, ["subject_mismatch"], "none"
    if depended.predicate != conflicting.predicate:
        return ImpactLabel.UNAFFECTED, ["predicate_mismatch"], "none"
    if not _ranges_overlap(
        depended.valid_from,
        depended.valid_to,
        conflicting.valid_from,
        conflicting.valid_to,
    ):
        return ImpactLabel.UNAFFECTED, ["valid_time_non_overlap"], "claim_to_decision"
    if _aware(conflicting.recorded_at) <= _aware(decision.known_at):
        return (
            ImpactLabel.INFORMATIONAL,
            ["conflict_known_at_or_before_decision"],
            "conflict_with",
        )
    return (
        ImpactLabel.REVIEW_SUGGESTED,
        ["conflicting_source_series"],
        "conflict_with",
    )


def _classify_policy_change(
    *,
    decision: DecisionRecord,
    prior_policy_id: str,
    new_policy: Any,
    policies: list[Any],
) -> tuple[ImpactLabel, list[str], str]:
    prior = next((p for p in policies if p.policy_version_id == prior_policy_id), None)
    if prior is None:
        return ImpactLabel.UNAFFECTED, ["missing_prior_policy"], "none"
    if prior.policy_document_id != new_policy.policy_document_id:
        return ImpactLabel.UNAFFECTED, ["different_policy_document"], "none"
    if prior.policy_version_id == new_policy.policy_version_id:
        return ImpactLabel.UNAFFECTED, ["same_policy_version"], "none"
    if new_policy.version_number <= prior.version_number:
        return ImpactLabel.UNAFFECTED, ["not_a_newer_policy_version"], "none"
    if decision.policy_version_id != prior.policy_version_id:
        return ImpactLabel.UNAFFECTED, ["decision_not_on_prior_policy"], "none"
    if not _range_contains(new_policy.effective_from, new_policy.effective_to, decision.valid_at):
        return ImpactLabel.UNAFFECTED, ["policy_effective_time_non_overlap"], "policy_to_decision"
    if _aware(new_policy.recorded_at) <= _aware(decision.known_at):
        return (
            ImpactLabel.INFORMATIONAL,
            ["policy_not_after_decision_known_at"],
            "policy_to_decision",
        )
    return (
        ImpactLabel.REASSESSMENT_REQUIRED,
        ["newer_policy_version_covers_decision_valid_at"],
        "policy_to_decision",
    )


def label_decision(scenario: Scenario, decision_id: str) -> GroundTruthAssessment:
    """Assign independent ground truth for one candidate decision."""
    decisions = _decision_map(scenario)
    assertions = _assertion_map(scenario)
    decision = decisions[decision_id]
    event = scenario.changed_fact
    trigger_type = event.trigger_type

    if trigger_type in {
        "assertion_correction",
        "assertion_supersession",
        "assertion_retraction",
    }:
        related_id = event.related_assertion_id or event.trigger_assertion_id
        trigger_id = event.trigger_assertion_id
        if related_id is None or trigger_id is None:
            label, reasons, dep = (
                ImpactLabel.BLOCKED_PENDING_VERIFICATION,
                ["missing_trigger_refs"],
                "none",
            )
            supporting: list[str] = []
        else:
            depended = assertions[related_id]
            trigger = assertions[trigger_id]
            label, reasons, dep = _classify_assertion_change(
                trigger_type=trigger_type,
                decision=decision,
                depended=depended,
                trigger=trigger,
            )
            supporting = [related_id, trigger_id] if label != ImpactLabel.UNAFFECTED else [related_id]

    elif trigger_type == "conflicting_assertion":
        trigger_id = event.trigger_assertion_id
        related_id = event.related_assertion_id
        if trigger_id is None or related_id is None:
            label, reasons, dep = (
                ImpactLabel.BLOCKED_PENDING_VERIFICATION,
                ["missing_trigger_refs"],
                "none",
            )
            supporting = []
        else:
            label, reasons, dep = _classify_conflict(
                decision=decision,
                depended=assertions[related_id],
                conflicting=assertions[trigger_id],
            )
            supporting = [related_id, trigger_id]

    elif trigger_type == "policy_version_change":
        new_id = event.trigger_policy_version_id
        if new_id is None:
            label, reasons, dep = (
                ImpactLabel.BLOCKED_PENDING_VERIFICATION,
                ["missing_policy_trigger"],
                "none",
            )
            supporting = []
        else:
            new_policy = next(p for p in scenario.policies if p.policy_version_id == new_id)
            # Prior policy = the policy the decision pinned (same document family).
            label, reasons, dep = _classify_policy_change(
                decision=decision,
                prior_policy_id=decision.policy_version_id,
                new_policy=new_policy,
                policies=scenario.policies,
            )
            supporting = [decision.policy_version_id, new_id]

    else:
        label, reasons, dep = (
            ImpactLabel.BLOCKED_PENDING_VERIFICATION,
            ["unknown_trigger_type"],
            "none",
        )
        supporting = []

    # Incomplete-evidence / missing-dependency category override for explicit flags.
    if scenario.category == "temporal_boundaries_incomplete":
        meta = decision.snapshot_hash
        if meta.endswith(":missing_dep"):
            label, reasons, dep = (
                ImpactLabel.UNAFFECTED,
                ["missing_dependency_link"],
                "none",
            )
            supporting = []
        elif meta.endswith(":ambiguous"):
            label, reasons, dep = (
                ImpactLabel.BLOCKED_PENDING_VERIFICATION,
                ["ambiguous_evidence"],
                "claim_to_decision",
            )

    explanation = (
        f"category={scenario.category}; trigger={trigger_type}; "
        f"label={label.value}; reasons={','.join(reasons)}"
    )
    return GroundTruthAssessment(
        decision_id=decision_id,
        expected_classification=label,
        expected_impacted=impacted_from_label(label),
        reason_codes=reasons,
        dependency_relationship=dep,
        supporting_evidence_ids=supporting,
        explanation=explanation,
    )


def label_scenario(scenario: Scenario) -> GroundTruthRecord:
    assessments = [label_decision(scenario, did) for did in scenario.candidate_decision_ids]
    return GroundTruthRecord(scenario_id=scenario.scenario_id, assessments=assessments)
