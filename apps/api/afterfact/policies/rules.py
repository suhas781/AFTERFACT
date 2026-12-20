"""Deterministic policy rules for AFTERFACT v1.1.

Rule: require_independent_bank_change_verification
-------------------------------------------------
Compares a previously known bank-reference claim with a proposed bank-reference
claim for the same supplier subject. Independent verification evidence is required
when the bank reference value changes.

Outcomes:
- PASS: no change, or change with matching independent verification.
- REVIEW_REQUIRED: bank reference changed without independent verification.
- INSUFFICIENT_EVIDENCE: missing/conflicting bank claims or incomplete inputs.

Edge cases:
- Multiple previous or proposed bank claims for the same subject → INSUFFICIENT_EVIDENCE.
- Verification present but value does not match the proposed bank reference → REVIEW_REQUIRED.
- Missing previous claim when evaluating a change decision → INSUFFICIENT_EVIDENCE.
- The LLM never evaluates this rule.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from afterfact.policies.schemas import DecisionOutcome, PolicyContent

DECISION_ENGINE_VERSION = "bank_change_v1"
SUPPORTED_ENGINE_VERSIONS = frozenset({DECISION_ENGINE_VERSION})
SNAPSHOT_SCHEMA_VERSION = "decision_snapshot_v1"


@dataclass(frozen=True)
class RuleEvidenceView:
    assertion_id: str
    source_version_id: str
    predicate: str
    object_value: dict[str, Any]
    role: str


@dataclass(frozen=True)
class RuleEvaluation:
    outcome: DecisionOutcome
    reason_codes: list[str]
    inputs: dict[str, Any]
    outputs: dict[str, Any]


def _bank_value(obj: dict[str, Any]) -> str | None:
    raw = obj.get("value")
    if raw is None:
        return None
    text = str(raw).strip()
    return text or None


def evaluate_independent_bank_change(
    policy: PolicyContent,
    *,
    subject_key: str,
    previous_claims: list[RuleEvidenceView],
    proposed_claims: list[RuleEvidenceView],
    verification_claims: list[RuleEvidenceView],
) -> RuleEvaluation:
    """Evaluate require_independent_bank_change_verification deterministically."""
    if policy.rule_id != "require_independent_bank_change_verification":
        return RuleEvaluation(
            outcome=DecisionOutcome.INSUFFICIENT_EVIDENCE,
            reason_codes=["unsupported_rule_id"],
            inputs={"subject_key": subject_key},
            outputs={},
        )

    inputs: dict[str, Any] = {
        "subject_key": subject_key,
        "bank_predicate": policy.bank_predicate,
        "independent_verification_predicate": policy.independent_verification_predicate,
        "previous_claim_ids": [c.assertion_id for c in previous_claims],
        "proposed_claim_ids": [c.assertion_id for c in proposed_claims],
        "verification_claim_ids": [c.assertion_id for c in verification_claims],
    }

    if len(previous_claims) != 1 or len(proposed_claims) != 1:
        return RuleEvaluation(
            outcome=DecisionOutcome.INSUFFICIENT_EVIDENCE,
            reason_codes=["missing_or_conflicting_bank_claims"],
            inputs=inputs,
            outputs={
                "previous_count": len(previous_claims),
                "proposed_count": len(proposed_claims),
            },
        )

    previous_value = _bank_value(previous_claims[0].object_value)
    proposed_value = _bank_value(proposed_claims[0].object_value)
    if previous_value is None or proposed_value is None:
        return RuleEvaluation(
            outcome=DecisionOutcome.INSUFFICIENT_EVIDENCE,
            reason_codes=["bank_value_missing"],
            inputs=inputs,
            outputs={},
        )

    inputs["previous_bank_reference"] = previous_value
    inputs["proposed_bank_reference"] = proposed_value

    if previous_value == proposed_value:
        return RuleEvaluation(
            outcome=DecisionOutcome.PASS,
            reason_codes=["bank_reference_unchanged"],
            inputs=inputs,
            outputs={"changed": False},
        )

    if len(verification_claims) == 0:
        return RuleEvaluation(
            outcome=DecisionOutcome.REVIEW_REQUIRED,
            reason_codes=["bank_change_missing_independent_verification"],
            inputs=inputs,
            outputs={"changed": True, "verification_present": False},
        )

    if len(verification_claims) > 1:
        return RuleEvaluation(
            outcome=DecisionOutcome.INSUFFICIENT_EVIDENCE,
            reason_codes=["conflicting_independent_verification"],
            inputs=inputs,
            outputs={"verification_count": len(verification_claims)},
        )

    verification_value = _bank_value(verification_claims[0].object_value)
    inputs["verification_bank_reference"] = verification_value
    if verification_value is None or verification_value != proposed_value:
        return RuleEvaluation(
            outcome=DecisionOutcome.REVIEW_REQUIRED,
            reason_codes=["verification_does_not_match_proposed_bank_reference"],
            inputs=inputs,
            outputs={"changed": True, "verification_present": True, "verification_matches": False},
        )

    return RuleEvaluation(
        outcome=DecisionOutcome.PASS,
        reason_codes=["bank_change_independently_verified"],
        inputs=inputs,
        outputs={"changed": True, "verification_present": True, "verification_matches": True},
    )


def evaluate_with_engine(
    engine_version: str,
    policy: PolicyContent,
    *,
    subject_key: str,
    previous_claims: list[RuleEvidenceView],
    proposed_claims: list[RuleEvidenceView],
    verification_claims: list[RuleEvidenceView],
) -> RuleEvaluation:
    """Dispatch by decision engine version."""
    if engine_version not in SUPPORTED_ENGINE_VERSIONS:
        return RuleEvaluation(
            outcome=DecisionOutcome.INSUFFICIENT_EVIDENCE,
            reason_codes=["unsupported_decision_engine_version"],
            inputs={"engine_version": engine_version},
            outputs={"supported": False},
        )
    return evaluate_independent_bank_change(
        policy,
        subject_key=subject_key,
        previous_claims=previous_claims,
        proposed_claims=proposed_claims,
        verification_claims=verification_claims,
    )
