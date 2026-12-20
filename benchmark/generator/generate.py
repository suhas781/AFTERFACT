"""Deterministic ATIB-100 dataset + ground-truth generation."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from benchmark import DATASET_VERSION, GENERATOR_VERSION
from benchmark.contract import GroundTruthRecord
from benchmark.generator.ids import content_hash, sid
from benchmark.generator.models import (
    CATEGORIES,
    CATEGORY_TITLES,
    AssertionRecord,
    ChangedFactEvent,
    DecisionRecord,
    PolicyRecord,
    Scenario,
    SourceRecord,
)
from benchmark.ground_truth.reference_rules import label_scenario
from benchmark.paths import DATASET_JSONL, DATASETS_DIR, GROUND_TRUTH_JSONL, GROUND_TRUTH_DIR, MANIFEST_JSON

DEFAULT_SEED = 20261220


def _dt(year: int, month: int, day: int, hour: int = 12) -> datetime:
    return datetime(year, month, day, hour, 0, 0, tzinfo=UTC)


def _source(
    scenario_id: str,
    *,
    role: str,
    name: str,
    received_at: datetime,
    text: str,
) -> SourceRecord:
    return SourceRecord(
        source_id=sid(scenario_id, f"src-{role}"),
        source_version_id=sid(scenario_id, f"sv-{role}"),
        display_name=name,
        received_at=received_at,
        content_text=text,
        content_sha256=content_hash(scenario_id, f"sv-{role}"),
    )


def _assertion(
    scenario_id: str,
    *,
    role: str,
    series_role: str,
    version: int,
    source_version_id: str,
    subject: str,
    predicate: str,
    value: str,
    valid_from: datetime,
    valid_to: datetime | None,
    recorded_at: datetime,
    status: str = "active",
    supersedes: str | None = None,
) -> AssertionRecord:
    return AssertionRecord(
        assertion_id=sid(scenario_id, f"as-{role}"),
        assertion_series_id=sid(scenario_id, f"series-{series_role}"),
        version_number=version,
        source_version_id=source_version_id,
        subject_key=subject,
        predicate=predicate,
        object_value={"value": value},
        valid_from=valid_from,
        valid_to=valid_to,
        recorded_at=recorded_at,
        status=status,  # type: ignore[arg-type]
        supersedes_assertion_id=supersedes,
    )


def _policy(
    scenario_id: str,
    *,
    role: str,
    doc_role: str,
    version: int,
    effective_from: datetime,
    effective_to: datetime | None,
    recorded_at: datetime,
) -> PolicyRecord:
    return PolicyRecord(
        policy_document_id=sid(scenario_id, f"pdoc-{doc_role}"),
        policy_version_id=sid(scenario_id, f"pv-{role}"),
        version_number=version,
        effective_from=effective_from,
        effective_to=effective_to,
        recorded_at=recorded_at,
        content={
            "rule_id": "require_independent_bank_change_verification",
            "rule_version": str(version),
            "bank_predicate": "bank_reference",
            "independent_verification_predicate": "bank_reference_independent_verification",
        },
    )


def _decision(
    scenario_id: str,
    *,
    role: str,
    subject: str,
    valid_at: datetime,
    known_at: datetime,
    decision_time: datetime,
    policy_version_id: str,
    evidence: list[str],
    outcome: str = "PASS",
    hash_suffix: str = "",
) -> DecisionRecord:
    return DecisionRecord(
        decision_id=sid(scenario_id, f"dec-{role}"),
        decision_key=f"{scenario_id}-{role}",
        subject_key=subject,
        valid_at=valid_at,
        known_at=known_at,
        decision_time=decision_time,
        policy_version_id=policy_version_id,
        evidence_assertion_ids=evidence,
        outcome=outcome,
        snapshot_hash=content_hash(scenario_id, f"snap-{role}") + hash_suffix,
    )


def _pack(
    scenario_id: str,
    category: str,
    description: str,
    construction_rule: str,
    analysis_timestamp: datetime,
    sources: list[SourceRecord],
    assertions: list[AssertionRecord],
    policies: list[PolicyRecord],
    decisions: list[DecisionRecord],
    changed_fact: ChangedFactEvent,
) -> Scenario:
    if len(decisions) != 5:
        msg = f"{scenario_id}: expected 5 decisions, got {len(decisions)}"
        raise ValueError(msg)
    return Scenario(
        scenario_id=scenario_id,
        category=category,  # type: ignore[arg-type]
        description=description,
        construction_rule=construction_rule,
        analysis_timestamp=analysis_timestamp,
        sources=sources,
        assertions=assertions,
        policies=policies,
        decisions=decisions,
        changed_fact=changed_fact,
        candidate_decision_ids=[d.decision_id for d in decisions],
    )


def _build_category_scenario(category: str, index: int, seed: int) -> Scenario:
    """Build one of ten variants for a category (index 0..9)."""
    cat_idx = CATEGORIES.index(category)  # type: ignore[arg-type]
    n = cat_idx * 10 + index + 1
    scenario_id = f"ATIB-{n:03d}"
    # Base calendar offset per variant for diversity.
    base = _dt(2026, 1, 1) + timedelta(days=index * 3 + cat_idx)
    analysis = base + timedelta(days=120)
    subject_a = f"supplier:atib-{n:03d}-a"
    subject_b = f"supplier:atib-{n:03d}-b"
    subject_c = f"supplier:atib-{n:03d}-c"

    title = CATEGORY_TITLES[category]  # type: ignore[index]

    if category == "direct_assertion_correction":
        # D1 uses claim → reassessment; D2 non-overlap; D3 unused; D4 other subject;
        # D5 already-known correction (informational).
        src1 = _source(
            scenario_id,
            role="1",
            name=f"{title} letter {index}",
            received_at=base,
            text=f"Bank reference for {subject_a} is SYN-OLD-{n}.",
        )
        src2 = _source(
            scenario_id,
            role="2",
            name=f"{title} correction {index}",
            received_at=base + timedelta(days=40),
            text=f"Correction: bank reference for {subject_a} is SYN-NEW-{n}.",
        )
        a_old = _assertion(
            scenario_id,
            role="old",
            series_role="bank",
            version=1,
            source_version_id=src1.source_version_id,
            subject=subject_a,
            predicate="bank_reference",
            value=f"SYN-OLD-{n}",
            valid_from=base,
            valid_to=None,
            recorded_at=base + timedelta(hours=1),
        )
        a_new = _assertion(
            scenario_id,
            role="new",
            series_role="bank",
            version=2,
            source_version_id=src2.source_version_id,
            subject=subject_a,
            predicate="bank_reference",
            value=f"SYN-NEW-{n}",
            valid_from=base,
            valid_to=None,
            recorded_at=base + timedelta(days=40),
            status="active",
            supersedes=a_old.assertion_id,
        )
        a_old = a_old.model_copy(update={"status": "superseded", "recorded_to": a_new.recorded_at})
        a_other = _assertion(
            scenario_id,
            role="other",
            series_role="other",
            version=1,
            source_version_id=src1.source_version_id,
            subject=subject_b,
            predicate="bank_reference",
            value=f"SYN-OTHER-{n}",
            valid_from=base,
            valid_to=None,
            recorded_at=base + timedelta(hours=2),
        )
        a_unused = _assertion(
            scenario_id,
            role="unused",
            series_role="unused",
            version=1,
            source_version_id=src1.source_version_id,
            subject=subject_a,
            predicate="tax_id",
            value=f"TAX-{n}",
            valid_from=base,
            valid_to=None,
            recorded_at=base + timedelta(hours=3),
        )
        pol = _policy(
            scenario_id,
            role="v1",
            doc_role="main",
            version=1,
            effective_from=base - timedelta(days=30),
            effective_to=None,
            recorded_at=base - timedelta(days=30),
        )
        d1 = _decision(
            scenario_id,
            role="1",
            subject=subject_a,
            valid_at=base + timedelta(days=10),
            known_at=base + timedelta(days=10),
            decision_time=base + timedelta(days=10, hours=1),
            policy_version_id=pol.policy_version_id,
            evidence=[a_old.assertion_id],
        )
        d2 = _decision(
            scenario_id,
            role="2",
            subject=subject_a,
            valid_at=base - timedelta(days=5),  # before claim valid_from → non-overlap
            known_at=base + timedelta(days=10),
            decision_time=base + timedelta(days=10, hours=2),
            policy_version_id=pol.policy_version_id,
            evidence=[a_old.assertion_id],
        )
        d3 = _decision(
            scenario_id,
            role="3",
            subject=subject_a,
            valid_at=base + timedelta(days=10),
            known_at=base + timedelta(days=10),
            decision_time=base + timedelta(days=10, hours=3),
            policy_version_id=pol.policy_version_id,
            evidence=[a_unused.assertion_id],
        )
        d4 = _decision(
            scenario_id,
            role="4",
            subject=subject_b,
            valid_at=base + timedelta(days=10),
            known_at=base + timedelta(days=10),
            decision_time=base + timedelta(days=10, hours=4),
            policy_version_id=pol.policy_version_id,
            evidence=[a_other.assertion_id],
        )
        d5 = _decision(
            scenario_id,
            role="5",
            subject=subject_a,
            valid_at=base + timedelta(days=10),
            known_at=base + timedelta(days=50),  # after correction recorded
            decision_time=base + timedelta(days=50, hours=1),
            policy_version_id=pol.policy_version_id,
            evidence=[a_old.assertion_id],
        )
        return _pack(
            scenario_id,
            category,
            f"{title}: correction of relied-upon bank_reference (variant {index}, seed={seed})",
            "Correct depended claim with valid-time overlap after known_at; "
            "four distractors: non-overlap, unused predicate, other subject, already-known.",
            analysis,
            [src1, src2],
            [a_old, a_new, a_other, a_unused],
            [pol],
            [d1, d2, d3, d4, d5],
            ChangedFactEvent(
                trigger_type="assertion_correction",
                description="Corrected bank_reference on subject_a",
                trigger_assertion_id=a_new.assertion_id,
                related_assertion_id=a_old.assertion_id,
                subject_key=subject_a,
                predicate="bank_reference",
            ),
        )

    if category == "valid_time_non_overlap":
        # Change only overlaps some decisions; primary expected unaffected for overlapped-out.
        src1 = _source(
            scenario_id,
            role="1",
            name=f"VT letter {index}",
            received_at=base,
            text=f"Reference SYN-VT-{n} valid from window A only.",
        )
        src2 = _source(
            scenario_id,
            role="2",
            name=f"VT correction {index}",
            received_at=base + timedelta(days=60),
            text=f"Corrected SYN-VT-NEW-{n} for window A.",
        )
        vf, vt = base, base + timedelta(days=30)
        a_old = _assertion(
            scenario_id,
            role="old",
            series_role="bank",
            version=1,
            source_version_id=src1.source_version_id,
            subject=subject_a,
            predicate="bank_reference",
            value=f"SYN-VT-{n}",
            valid_from=vf,
            valid_to=vt,
            recorded_at=base + timedelta(hours=1),
        )
        a_new = _assertion(
            scenario_id,
            role="new",
            series_role="bank",
            version=2,
            source_version_id=src2.source_version_id,
            subject=subject_a,
            predicate="bank_reference",
            value=f"SYN-VT-NEW-{n}",
            valid_from=vf,
            valid_to=vt,
            recorded_at=base + timedelta(days=60),
            supersedes=a_old.assertion_id,
        )
        a_old = a_old.model_copy(update={"status": "superseded"})
        pol = _policy(
            scenario_id,
            role="v1",
            doc_role="main",
            version=1,
            effective_from=base - timedelta(days=10),
            effective_to=None,
            recorded_at=base - timedelta(days=10),
        )
        # All five use the claim but only D1 has valid_at inside [vf, vt)
        decisions = []
        for i, offset_days in enumerate([5, 40, 50, 60, 90]):
            decisions.append(
                _decision(
                    scenario_id,
                    role=str(i + 1),
                    subject=subject_a,
                    valid_at=base + timedelta(days=offset_days),
                    known_at=base + timedelta(days=15),
                    decision_time=base + timedelta(days=15, hours=i),
                    policy_version_id=pol.policy_version_id,
                    evidence=[a_old.assertion_id],
                )
            )
        return _pack(
            scenario_id,
            category,
            f"{title}: changed claim window does not cover most decisions (variant {index})",
            "Bounded valid-time claim corrected; only decisions with valid_at in window affected.",
            analysis,
            [src1, src2],
            [a_old, a_new],
            [pol],
            decisions,
            ChangedFactEvent(
                trigger_type="assertion_correction",
                description="Correction inside closed-open valid window",
                trigger_assertion_id=a_new.assertion_id,
                related_assertion_id=a_old.assertion_id,
                subject_key=subject_a,
                predicate="bank_reference",
            ),
        )

    if category == "late_arriving_evidence":
        src1 = _source(
            scenario_id,
            role="1",
            name=f"Late base {index}",
            received_at=base,
            text=f"Original SYN-LATE-{n}",
        )
        src2 = _source(
            scenario_id,
            role="2",
            name=f"Late correction {index}",
            received_at=base + timedelta(days=90),
            text=f"Backdated correction SYN-LATE-NEW-{n} effective {base.date()}",
        )
        a_old = _assertion(
            scenario_id,
            role="old",
            series_role="bank",
            version=1,
            source_version_id=src1.source_version_id,
            subject=subject_a,
            predicate="bank_reference",
            value=f"SYN-LATE-{n}",
            valid_from=base,
            valid_to=None,
            recorded_at=base + timedelta(hours=1),
        )
        a_new = _assertion(
            scenario_id,
            role="new",
            series_role="bank",
            version=2,
            source_version_id=src2.source_version_id,
            subject=subject_a,
            predicate="bank_reference",
            value=f"SYN-LATE-NEW-{n}",
            valid_from=base,  # backdated valid time
            valid_to=None,
            recorded_at=base + timedelta(days=90),
            supersedes=a_old.assertion_id,
        )
        a_old = a_old.model_copy(update={"status": "superseded"})
        pol = _policy(
            scenario_id,
            role="v1",
            doc_role="main",
            version=1,
            effective_from=base - timedelta(days=5),
            effective_to=None,
            recorded_at=base - timedelta(days=5),
        )
        # D1 decided early → reassessment; D5 known after late arrival → informational
        decisions = [
            _decision(
                scenario_id,
                role="1",
                subject=subject_a,
                valid_at=base + timedelta(days=5),
                known_at=base + timedelta(days=5),
                decision_time=base + timedelta(days=5, hours=1),
                policy_version_id=pol.policy_version_id,
                evidence=[a_old.assertion_id],
            ),
            _decision(
                scenario_id,
                role="2",
                subject=subject_b,
                valid_at=base + timedelta(days=5),
                known_at=base + timedelta(days=5),
                decision_time=base + timedelta(days=5, hours=2),
                policy_version_id=pol.policy_version_id,
                evidence=[a_old.assertion_id],  # wrong subject on claim vs decision subject but uses claim
            ),
            _decision(
                scenario_id,
                role="3",
                subject=subject_a,
                valid_at=base - timedelta(days=2),
                known_at=base + timedelta(days=5),
                decision_time=base + timedelta(days=5, hours=3),
                policy_version_id=pol.policy_version_id,
                evidence=[a_old.assertion_id],
            ),
            _decision(
                scenario_id,
                role="4",
                subject=subject_a,
                valid_at=base + timedelta(days=5),
                known_at=base + timedelta(days=5),
                decision_time=base + timedelta(days=5, hours=4),
                policy_version_id=pol.policy_version_id,
                evidence=[],  # no evidence link — treated unused via missing id
            ),
            _decision(
                scenario_id,
                role="5",
                subject=subject_a,
                valid_at=base + timedelta(days=5),
                known_at=base + timedelta(days=100),
                decision_time=base + timedelta(days=100, hours=1),
                policy_version_id=pol.policy_version_id,
                evidence=[a_old.assertion_id],
            ),
        ]
        # Fix D4: needs an unused assertion so uses_assertion fails cleanly
        a_filler = _assertion(
            scenario_id,
            role="filler",
            series_role="filler",
            version=1,
            source_version_id=src1.source_version_id,
            subject=subject_c,
            predicate="bank_reference",
            value=f"SYN-FILL-{n}",
            valid_from=base,
            valid_to=None,
            recorded_at=base + timedelta(hours=2),
        )
        decisions[3] = decisions[3].model_copy(update={"evidence_assertion_ids": [a_filler.assertion_id]})
        return _pack(
            scenario_id,
            category,
            f"{title}: correction recorded after known_at with earlier valid_from (variant {index})",
            "Late-recorded successor with backdated valid time; known_at gates informational vs reassessment.",
            analysis,
            [src1, src2],
            [a_old, a_new, a_filler],
            [pol],
            decisions,
            ChangedFactEvent(
                trigger_type="assertion_correction",
                description="Late-arriving correction",
                trigger_assertion_id=a_new.assertion_id,
                related_assertion_id=a_old.assertion_id,
                subject_key=subject_a,
                predicate="bank_reference",
            ),
        )

    if category == "unused_or_unrelated_evidence":
        src1 = _source(
            scenario_id,
            role="1",
            name=f"Unrelated {index}",
            received_at=base,
            text=f"Tax id TAX-{n} and bank SYN-U-{n}",
        )
        src2 = _source(
            scenario_id,
            role="2",
            name=f"Unrelated corr {index}",
            received_at=base + timedelta(days=20),
            text=f"Tax id corrected TAX-NEW-{n}",
        )
        a_bank = _assertion(
            scenario_id,
            role="bank",
            series_role="bank",
            version=1,
            source_version_id=src1.source_version_id,
            subject=subject_a,
            predicate="bank_reference",
            value=f"SYN-U-{n}",
            valid_from=base,
            valid_to=None,
            recorded_at=base + timedelta(hours=1),
        )
        a_tax = _assertion(
            scenario_id,
            role="tax",
            series_role="tax",
            version=1,
            source_version_id=src1.source_version_id,
            subject=subject_a,
            predicate="tax_id",
            value=f"TAX-{n}",
            valid_from=base,
            valid_to=None,
            recorded_at=base + timedelta(hours=1),
        )
        a_tax2 = _assertion(
            scenario_id,
            role="tax2",
            series_role="tax",
            version=2,
            source_version_id=src2.source_version_id,
            subject=subject_a,
            predicate="tax_id",
            value=f"TAX-NEW-{n}",
            valid_from=base,
            valid_to=None,
            recorded_at=base + timedelta(days=20),
            supersedes=a_tax.assertion_id,
        )
        a_tax = a_tax.model_copy(update={"status": "superseded"})
        pol = _policy(
            scenario_id,
            role="v1",
            doc_role="main",
            version=1,
            effective_from=base - timedelta(days=1),
            effective_to=None,
            recorded_at=base - timedelta(days=1),
        )
        # All five use bank evidence only → all unaffected by tax correction
        # Except D1 which also listed tax → reassessment
        decisions = [
            _decision(
                scenario_id,
                role="1",
                subject=subject_a,
                valid_at=base + timedelta(days=2),
                known_at=base + timedelta(days=2),
                decision_time=base + timedelta(days=2, hours=1),
                policy_version_id=pol.policy_version_id,
                evidence=[a_bank.assertion_id, a_tax.assertion_id],
            ),
            *[
                _decision(
                    scenario_id,
                    role=str(i),
                    subject=subject_a,
                    valid_at=base + timedelta(days=2),
                    known_at=base + timedelta(days=2),
                    decision_time=base + timedelta(days=2, hours=i),
                    policy_version_id=pol.policy_version_id,
                    evidence=[a_bank.assertion_id],
                )
                for i in range(2, 6)
            ],
        ]
        return _pack(
            scenario_id,
            category,
            f"{title}: tax_id correction while decisions relied on bank_reference (variant {index})",
            "Changed assertion unused by four decisions; one decision also pinned tax_id.",
            analysis,
            [src1, src2],
            [a_bank, a_tax, a_tax2],
            [pol],
            decisions,
            ChangedFactEvent(
                trigger_type="assertion_correction",
                description="Unrelated tax_id correction",
                trigger_assertion_id=a_tax2.assertion_id,
                related_assertion_id=a_tax.assertion_id,
                subject_key=subject_a,
                predicate="tax_id",
            ),
        )

    if category == "conflicting_sources":
        src1 = _source(
            scenario_id,
            role="1",
            name=f"Conflict A {index}",
            received_at=base,
            text=f"Bank SYN-CA-{n}",
        )
        src2 = _source(
            scenario_id,
            role="2",
            name=f"Conflict B {index}",
            received_at=base + timedelta(days=15),
            text=f"Bank SYN-CB-{n} (conflicting series)",
        )
        a1 = _assertion(
            scenario_id,
            role="a",
            series_role="s1",
            version=1,
            source_version_id=src1.source_version_id,
            subject=subject_a,
            predicate="bank_reference",
            value=f"SYN-CA-{n}",
            valid_from=base,
            valid_to=None,
            recorded_at=base + timedelta(hours=1),
        )
        a2 = _assertion(
            scenario_id,
            role="b",
            series_role="s2",
            version=1,
            source_version_id=src2.source_version_id,
            subject=subject_a,
            predicate="bank_reference",
            value=f"SYN-CB-{n}",
            valid_from=base,
            valid_to=None,
            recorded_at=base + timedelta(days=15),
        )
        a_other = _assertion(
            scenario_id,
            role="c",
            series_role="s3",
            version=1,
            source_version_id=src1.source_version_id,
            subject=subject_b,
            predicate="bank_reference",
            value=f"SYN-CC-{n}",
            valid_from=base,
            valid_to=None,
            recorded_at=base + timedelta(hours=2),
        )
        pol = _policy(
            scenario_id,
            role="v1",
            doc_role="main",
            version=1,
            effective_from=base - timedelta(days=2),
            effective_to=None,
            recorded_at=base - timedelta(days=2),
        )
        decisions = [
            _decision(
                scenario_id,
                role="1",
                subject=subject_a,
                valid_at=base + timedelta(days=3),
                known_at=base + timedelta(days=3),
                decision_time=base + timedelta(days=3, hours=1),
                policy_version_id=pol.policy_version_id,
                evidence=[a1.assertion_id],
            ),
            _decision(
                scenario_id,
                role="2",
                subject=subject_a,
                valid_at=base + timedelta(days=3),
                known_at=base + timedelta(days=20),  # conflict already known
                decision_time=base + timedelta(days=20, hours=1),
                policy_version_id=pol.policy_version_id,
                evidence=[a1.assertion_id],
            ),
            _decision(
                scenario_id,
                role="3",
                subject=subject_b,
                valid_at=base + timedelta(days=3),
                known_at=base + timedelta(days=3),
                decision_time=base + timedelta(days=3, hours=2),
                policy_version_id=pol.policy_version_id,
                evidence=[a_other.assertion_id],
            ),
            _decision(
                scenario_id,
                role="4",
                subject=subject_a,
                valid_at=base + timedelta(days=3),
                known_at=base + timedelta(days=3),
                decision_time=base + timedelta(days=3, hours=3),
                policy_version_id=pol.policy_version_id,
                evidence=[a1.assertion_id],
            ),
            _decision(
                scenario_id,
                role="5",
                subject=subject_a,
                valid_at=base + timedelta(days=3),
                known_at=base + timedelta(days=3),
                decision_time=base + timedelta(days=3, hours=4),
                policy_version_id=pol.policy_version_id,
                evidence=[a1.assertion_id],
            ),
        ]
        return _pack(
            scenario_id,
            category,
            f"{title}: two series conflict on bank_reference (variant {index})",
            "Conflicting assertion after known_at → review_suggested; known-before → informational; other subject → unaffected.",
            analysis,
            [src1, src2],
            [a1, a2, a_other],
            [pol],
            decisions,
            ChangedFactEvent(
                trigger_type="conflicting_assertion",
                description="Conflicting bank_reference series",
                trigger_assertion_id=a2.assertion_id,
                related_assertion_id=a1.assertion_id,
                subject_key=subject_a,
                predicate="bank_reference",
            ),
        )

    if category == "supersession_retraction_expiry":
        src1 = _source(
            scenario_id,
            role="1",
            name=f"Supersede base {index}",
            received_at=base,
            text=f"SYN-SUP-{n}",
        )
        src2 = _source(
            scenario_id,
            role="2",
            name=f"Supersede next {index}",
            received_at=base + timedelta(days=25),
            text=f"SYN-SUP-NEW-{n}",
        )
        a_old = _assertion(
            scenario_id,
            role="old",
            series_role="bank",
            version=1,
            source_version_id=src1.source_version_id,
            subject=subject_a,
            predicate="bank_reference",
            value=f"SYN-SUP-{n}",
            valid_from=base,
            valid_to=base + timedelta(days=60) if index % 2 == 0 else None,
            recorded_at=base + timedelta(hours=1),
        )
        trigger_type = "assertion_retraction" if index % 2 == 1 else "assertion_supersession"
        a_new = _assertion(
            scenario_id,
            role="new",
            series_role="bank",
            version=2,
            source_version_id=src2.source_version_id,
            subject=subject_a,
            predicate="bank_reference",
            value=f"SYN-SUP-NEW-{n}",
            valid_from=base,
            valid_to=a_old.valid_to,
            recorded_at=base + timedelta(days=25),
            status="retracted" if trigger_type == "assertion_retraction" else "active",
            supersedes=a_old.assertion_id,
        )
        a_old = a_old.model_copy(
            update={
                "status": "retracted" if trigger_type == "assertion_retraction" else "superseded"
            }
        )
        pol = _policy(
            scenario_id,
            role="v1",
            doc_role="main",
            version=1,
            effective_from=base - timedelta(days=3),
            effective_to=None,
            recorded_at=base - timedelta(days=3),
        )
        decisions = [
            _decision(
                scenario_id,
                role="1",
                subject=subject_a,
                valid_at=base + timedelta(days=5),
                known_at=base + timedelta(days=5),
                decision_time=base + timedelta(days=5, hours=1),
                policy_version_id=pol.policy_version_id,
                evidence=[a_old.assertion_id],
            ),
            _decision(
                scenario_id,
                role="2",
                subject=subject_a,
                valid_at=base + timedelta(days=90),  # past expiry when bounded
                known_at=base + timedelta(days=5),
                decision_time=base + timedelta(days=5, hours=2),
                policy_version_id=pol.policy_version_id,
                evidence=[a_old.assertion_id],
            ),
            _decision(
                scenario_id,
                role="3",
                subject=subject_b,
                valid_at=base + timedelta(days=5),
                known_at=base + timedelta(days=5),
                decision_time=base + timedelta(days=5, hours=3),
                policy_version_id=pol.policy_version_id,
                evidence=[a_old.assertion_id],
            ),
            _decision(
                scenario_id,
                role="4",
                subject=subject_a,
                valid_at=base + timedelta(days=5),
                known_at=base + timedelta(days=30),
                decision_time=base + timedelta(days=30, hours=1),
                policy_version_id=pol.policy_version_id,
                evidence=[a_old.assertion_id],
            ),
            _decision(
                scenario_id,
                role="5",
                subject=subject_a,
                valid_at=base + timedelta(days=5),
                known_at=base + timedelta(days=5),
                decision_time=base + timedelta(days=5, hours=4),
                policy_version_id=pol.policy_version_id,
                evidence=[a_old.assertion_id],
            ),
        ]
        return _pack(
            scenario_id,
            category,
            f"{title}: {trigger_type} (variant {index})",
            "Supersession or retraction of depended claim; expiry window variants on even indices.",
            analysis,
            [src1, src2],
            [a_old, a_new],
            [pol],
            decisions,
            ChangedFactEvent(
                trigger_type=trigger_type,
                description=f"{trigger_type} event",
                trigger_assertion_id=a_new.assertion_id,
                related_assertion_id=a_old.assertion_id,
                subject_key=subject_a,
                predicate="bank_reference",
            ),
        )

    if category == "future_only_policy_changes":
        src1 = _source(
            scenario_id,
            role="1",
            name=f"Pol future {index}",
            received_at=base,
            text=f"Evidence SYN-PF-{n}",
        )
        a1 = _assertion(
            scenario_id,
            role="bank",
            series_role="bank",
            version=1,
            source_version_id=src1.source_version_id,
            subject=subject_a,
            predicate="bank_reference",
            value=f"SYN-PF-{n}",
            valid_from=base,
            valid_to=None,
            recorded_at=base + timedelta(hours=1),
        )
        p1 = _policy(
            scenario_id,
            role="v1",
            doc_role="main",
            version=1,
            effective_from=base - timedelta(days=10),
            effective_to=None,
            recorded_at=base - timedelta(days=10),
        )
        # New policy only effective in the future relative to decision valid_at
        future_start = base + timedelta(days=100)
        p2 = _policy(
            scenario_id,
            role="v2",
            doc_role="main",
            version=2,
            effective_from=future_start,
            effective_to=None,
            recorded_at=base + timedelta(days=20),
        )
        decisions = [
            _decision(
                scenario_id,
                role=str(i),
                subject=subject_a,
                valid_at=base + timedelta(days=5 + i),
                known_at=base + timedelta(days=5),
                decision_time=base + timedelta(days=5, hours=i),
                policy_version_id=p1.policy_version_id,
                evidence=[a1.assertion_id],
            )
            for i in range(1, 6)
        ]
        return _pack(
            scenario_id,
            category,
            f"{title}: newer policy effective only after decision valid_at (variant {index})",
            "Policy v2 effective_from after all candidate valid_at → unaffected.",
            analysis,
            [src1],
            [a1],
            [p1, p2],
            decisions,
            ChangedFactEvent(
                trigger_type="policy_version_change",
                description="Future-only policy version",
                trigger_policy_version_id=p2.policy_version_id,
            ),
        )

    if category == "retrospective_policy_changes":
        src1 = _source(
            scenario_id,
            role="1",
            name=f"Pol retro {index}",
            received_at=base,
            text=f"Evidence SYN-PR-{n}",
        )
        a1 = _assertion(
            scenario_id,
            role="bank",
            series_role="bank",
            version=1,
            source_version_id=src1.source_version_id,
            subject=subject_a,
            predicate="bank_reference",
            value=f"SYN-PR-{n}",
            valid_from=base,
            valid_to=None,
            recorded_at=base + timedelta(hours=1),
        )
        p1 = _policy(
            scenario_id,
            role="v1",
            doc_role="main",
            version=1,
            effective_from=base - timedelta(days=10),
            effective_to=None,
            recorded_at=base - timedelta(days=10),
        )
        p2 = _policy(
            scenario_id,
            role="v2",
            doc_role="main",
            version=2,
            effective_from=base - timedelta(days=10),  # covers past decisions
            effective_to=None,
            recorded_at=base + timedelta(days=30),
        )
        decisions = [
            _decision(
                scenario_id,
                role="1",
                subject=subject_a,
                valid_at=base + timedelta(days=5),
                known_at=base + timedelta(days=5),
                decision_time=base + timedelta(days=5, hours=1),
                policy_version_id=p1.policy_version_id,
                evidence=[a1.assertion_id],
            ),
            _decision(
                scenario_id,
                role="2",
                subject=subject_a,
                valid_at=base + timedelta(days=5),
                known_at=base + timedelta(days=40),  # policy already known
                decision_time=base + timedelta(days=40, hours=1),
                policy_version_id=p1.policy_version_id,
                evidence=[a1.assertion_id],
            ),
            _decision(
                scenario_id,
                role="3",
                subject=subject_a,
                valid_at=base + timedelta(days=5),
                known_at=base + timedelta(days=5),
                decision_time=base + timedelta(days=5, hours=2),
                policy_version_id=p2.policy_version_id,  # already on new policy
                evidence=[a1.assertion_id],
            ),
            _decision(
                scenario_id,
                role="4",
                subject=subject_b,
                valid_at=base + timedelta(days=5),
                known_at=base + timedelta(days=5),
                decision_time=base + timedelta(days=5, hours=3),
                policy_version_id=p1.policy_version_id,
                evidence=[a1.assertion_id],
            ),
            _decision(
                scenario_id,
                role="5",
                subject=subject_a,
                valid_at=base + timedelta(days=5),
                known_at=base + timedelta(days=5),
                decision_time=base + timedelta(days=5, hours=4),
                policy_version_id=p1.policy_version_id,
                evidence=[a1.assertion_id],
            ),
        ]
        return _pack(
            scenario_id,
            category,
            f"{title}: newer policy covers historical valid_at (variant {index})",
            "Retrospective policy effective interval; known_at and pinned version diversify labels.",
            analysis,
            [src1],
            [a1],
            [p1, p2],
            decisions,
            ChangedFactEvent(
                trigger_type="policy_version_change",
                description="Retrospective policy version",
                trigger_policy_version_id=p2.policy_version_id,
            ),
        )

    if category == "multi_decision_impact":
        src1 = _source(
            scenario_id,
            role="1",
            name=f"Multi {index}",
            received_at=base,
            text=f"Shared SYN-MD-{n}",
        )
        src2 = _source(
            scenario_id,
            role="2",
            name=f"Multi corr {index}",
            received_at=base + timedelta(days=22),
            text=f"Shared SYN-MD-NEW-{n}",
        )
        a_old = _assertion(
            scenario_id,
            role="old",
            series_role="bank",
            version=1,
            source_version_id=src1.source_version_id,
            subject=subject_a,
            predicate="bank_reference",
            value=f"SYN-MD-{n}",
            valid_from=base,
            valid_to=None,
            recorded_at=base + timedelta(hours=1),
        )
        a_new = _assertion(
            scenario_id,
            role="new",
            series_role="bank",
            version=2,
            source_version_id=src2.source_version_id,
            subject=subject_a,
            predicate="bank_reference",
            value=f"SYN-MD-NEW-{n}",
            valid_from=base,
            valid_to=None,
            recorded_at=base + timedelta(days=22),
            supersedes=a_old.assertion_id,
        )
        a_old = a_old.model_copy(update={"status": "superseded"})
        a_b = _assertion(
            scenario_id,
            role="b",
            series_role="b",
            version=1,
            source_version_id=src1.source_version_id,
            subject=subject_b,
            predicate="bank_reference",
            value=f"SYN-MDB-{n}",
            valid_from=base,
            valid_to=None,
            recorded_at=base + timedelta(hours=2),
        )
        pol = _policy(
            scenario_id,
            role="v1",
            doc_role="main",
            version=1,
            effective_from=base - timedelta(days=1),
            effective_to=None,
            recorded_at=base - timedelta(days=1),
        )
        # D1-D3 share claim (affected); D4 other subject; D5 known after change
        decisions = [
            _decision(
                scenario_id,
                role="1",
                subject=subject_a,
                valid_at=base + timedelta(days=4),
                known_at=base + timedelta(days=4),
                decision_time=base + timedelta(days=4, hours=1),
                policy_version_id=pol.policy_version_id,
                evidence=[a_old.assertion_id],
            ),
            _decision(
                scenario_id,
                role="2",
                subject=subject_a,
                valid_at=base + timedelta(days=6),
                known_at=base + timedelta(days=6),
                decision_time=base + timedelta(days=6, hours=1),
                policy_version_id=pol.policy_version_id,
                evidence=[a_old.assertion_id],
            ),
            _decision(
                scenario_id,
                role="3",
                subject=subject_a,
                valid_at=base + timedelta(days=8),
                known_at=base + timedelta(days=8),
                decision_time=base + timedelta(days=8, hours=1),
                policy_version_id=pol.policy_version_id,
                evidence=[a_old.assertion_id],
            ),
            _decision(
                scenario_id,
                role="4",
                subject=subject_b,
                valid_at=base + timedelta(days=4),
                known_at=base + timedelta(days=4),
                decision_time=base + timedelta(days=4, hours=2),
                policy_version_id=pol.policy_version_id,
                evidence=[a_b.assertion_id],
            ),
            _decision(
                scenario_id,
                role="5",
                subject=subject_a,
                valid_at=base + timedelta(days=4),
                known_at=base + timedelta(days=30),
                decision_time=base + timedelta(days=30, hours=1),
                policy_version_id=pol.policy_version_id,
                evidence=[a_old.assertion_id],
            ),
        ]
        return _pack(
            scenario_id,
            category,
            f"{title}: shared claim affects multiple decisions (variant {index})",
            "Three impacted + one unrelated subject + one informational.",
            analysis,
            [src1, src2],
            [a_old, a_new, a_b],
            [pol],
            decisions,
            ChangedFactEvent(
                trigger_type="assertion_correction",
                description="Shared claim correction",
                trigger_assertion_id=a_new.assertion_id,
                related_assertion_id=a_old.assertion_id,
                subject_key=subject_a,
                predicate="bank_reference",
            ),
        )

    # temporal_boundaries_incomplete
    src1 = _source(
        scenario_id,
        role="1",
        name=f"Boundary {index}",
        received_at=base,
        text=f"Boundary SYN-TB-{n}",
    )
    src2 = _source(
        scenario_id,
        role="2",
        name=f"Boundary corr {index}",
        received_at=base + timedelta(days=18),
        text=f"Boundary SYN-TB-NEW-{n}",
    )
    # Closed-open boundary: valid_to == decision.valid_at → non-overlap
    vf = base
    vt = base + timedelta(days=10)
    a_old = _assertion(
        scenario_id,
        role="old",
        series_role="bank",
        version=1,
        source_version_id=src1.source_version_id,
        subject=subject_a,
        predicate="bank_reference",
        value=f"SYN-TB-{n}",
        valid_from=vf,
        valid_to=vt,
        recorded_at=base + timedelta(hours=1),
    )
    a_new = _assertion(
        scenario_id,
        role="new",
        series_role="bank",
        version=2,
        source_version_id=src2.source_version_id,
        subject=subject_a,
        predicate="bank_reference",
        value=f"SYN-TB-NEW-{n}",
        valid_from=vf,
        valid_to=vt,
        recorded_at=base + timedelta(days=18),
        supersedes=a_old.assertion_id,
    )
    a_old = a_old.model_copy(update={"status": "superseded"})
    pol = _policy(
        scenario_id,
        role="v1",
        doc_role="main",
        version=1,
        effective_from=base - timedelta(days=1),
        effective_to=None,
        recorded_at=base - timedelta(days=1),
    )
    decisions = [
        _decision(
            scenario_id,
            role="1",
            subject=subject_a,
            valid_at=base + timedelta(days=5),  # inside → reassessment
            known_at=base + timedelta(days=5),
            decision_time=base + timedelta(days=5, hours=1),
            policy_version_id=pol.policy_version_id,
            evidence=[a_old.assertion_id],
        ),
        _decision(
            scenario_id,
            role="2",
            subject=subject_a,
            valid_at=vt,  # exact upper bound → non-overlap (closed-open)
            known_at=base + timedelta(days=5),
            decision_time=base + timedelta(days=5, hours=2),
            policy_version_id=pol.policy_version_id,
            evidence=[a_old.assertion_id],
        ),
        _decision(
            scenario_id,
            role="3",
            subject=subject_a,
            valid_at=base + timedelta(days=5),
            known_at=base + timedelta(days=5),
            decision_time=base + timedelta(days=5, hours=3),
            policy_version_id=pol.policy_version_id,
            evidence=[a_old.assertion_id],
            hash_suffix=":missing_dep",
        ),
        _decision(
            scenario_id,
            role="4",
            subject=subject_a,
            valid_at=base + timedelta(days=5),
            known_at=base + timedelta(days=5),
            decision_time=base + timedelta(days=5, hours=4),
            policy_version_id=pol.policy_version_id,
            evidence=[a_old.assertion_id],
            hash_suffix=":ambiguous",
        ),
        _decision(
            scenario_id,
            role="5",
            subject=subject_a,
            valid_at=vf,  # exact lower bound → contained
            known_at=base + timedelta(days=5),
            decision_time=base + timedelta(days=5, hours=5),
            policy_version_id=pol.policy_version_id,
            evidence=[a_old.assertion_id],
        ),
    ]
    return _pack(
        scenario_id,
        category,
        f"{title}: closed-open boundaries and incomplete links (variant {index})",
        "Boundary at valid_to excluded; missing_dep and ambiguous flagged via snapshot_hash suffix.",
        analysis,
        [src1, src2],
        [a_old, a_new],
        [pol],
        decisions,
        ChangedFactEvent(
            trigger_type="assertion_correction",
            description="Boundary correction",
            trigger_assertion_id=a_new.assertion_id,
            related_assertion_id=a_old.assertion_id,
            subject_key=subject_a,
            predicate="bank_reference",
        ),
    )


def build_scenarios(*, seed: int = DEFAULT_SEED, count: int = 100) -> list[Scenario]:
    if count != 100:
        msg = "ATIB-100 generator requires count=100"
        raise ValueError(msg)
    # seed is recorded for reproducibility; construction is fully deterministic from seed+ids.
    _ = seed
    scenarios: list[Scenario] = []
    for category in CATEGORIES:
        for index in range(10):
            scenarios.append(_build_category_scenario(category, index, seed))
    if len(scenarios) != 100:
        msg = f"expected 100 scenarios, got {len(scenarios)}"
        raise ValueError(msg)
    return scenarios


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _dump_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row, default=str, sort_keys=True) + "\n")


def generate_dataset(
    *,
    seed: int = DEFAULT_SEED,
    count: int = 100,
    dataset_path: Path = DATASET_JSONL,
    ground_truth_path: Path = GROUND_TRUTH_JSONL,
    manifest_path: Path = MANIFEST_JSON,
) -> dict[str, Any]:
    """Generate dataset, independent ground truth, and manifest with checksums."""
    scenarios = build_scenarios(seed=seed, count=count)
    gt_records: list[GroundTruthRecord] = [label_scenario(s) for s in scenarios]

    DATASETS_DIR.mkdir(parents=True, exist_ok=True)
    GROUND_TRUTH_DIR.mkdir(parents=True, exist_ok=True)

    _dump_jsonl(dataset_path, [s.model_dump(mode="json") for s in scenarios])
    _dump_jsonl(ground_truth_path, [g.model_dump(mode="json") for g in gt_records])

    category_counts = {c: 10 for c in CATEGORIES}
    assessment_count = sum(len(g.assessments) for g in gt_records)
    created_at = datetime.now(tz=UTC).isoformat()

    # Placeholder checksums updated after write
    manifest: dict[str, Any] = {
        "dataset_version": DATASET_VERSION,
        "generator_version": GENERATOR_VERSION,
        "seed": seed,
        "scenario_count": len(scenarios),
        "decision_assessment_count": assessment_count,
        "category_counts": category_counts,
        "creation_timestamp": created_at,
        "dataset_path": dataset_path.relative_to(dataset_path.parents[1]).as_posix(),
        "ground_truth_path": ground_truth_path.relative_to(
            ground_truth_path.parents[1]
        ).as_posix(),
        "sha256": {},
        "declaration": (
            "ATIB-100 is a self-authored synthetic benchmark. It is not an independently "
            "validated industry benchmark and is not claimed to represent all enterprises."
        ),
    }
    manifest["sha256"] = {
        "atib_100.jsonl": _sha256_file(dataset_path),
        "atib_100_ground_truth.jsonl": _sha256_file(ground_truth_path),
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    manifest["sha256"]["manifest.json"] = _sha256_file(manifest_path)
    # Rewrite with self-checksum of previous body omitted — store dataset+gt only (stable).
    manifest["sha256"].pop("manifest.json", None)
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest
