"""AFTERFACT baseline — production impact-analysis service (no pgvector)."""

from __future__ import annotations

import time
from datetime import UTC, datetime

from sqlalchemy.orm import Session, sessionmaker

from benchmark.baselines.base import ApproachName
from benchmark.baselines.afterfact.materialize import materialize_and_analyse
from benchmark.contract import DecisionAssessment, ImpactLabel, ScenarioResult, impacted_from_label
from benchmark.generator.models import Scenario


class AfterfactBaseline:
    name = ApproachName.AFTERFACT

    def __init__(self, session_factory: sessionmaker[Session] | None = None):
        self.session_factory = session_factory

    def run_scenario(self, scenario: Scenario, *, mode: str) -> ScenarioResult:
        started = datetime.now(tz=UTC)
        t0 = time.perf_counter()
        if self.session_factory is None:
            failure = "afterfact_baseline_requires_benchmark_database_session"
            assessments = [
                DecisionAssessment(
                    scenario_id=scenario.scenario_id,
                    decision_id=did,
                    predicted_classification=ImpactLabel.UNAFFECTED,
                    predicted_impacted=False,
                    reason_codes=[],
                    evidence_references=[],
                    execution_metadata={"mode": mode},
                    failure=failure,
                )
                for did in scenario.candidate_decision_ids
            ]
            return ScenarioResult(
                scenario_id=scenario.scenario_id,
                approach=self.name.value,
                assessments=assessments,
                latency_ms=(time.perf_counter() - t0) * 1000.0,
                cost_usd=None,
                failure=failure,
                metadata={
                    "mode": mode,
                    "uses_pgvector": False,
                    "started_at": started.isoformat(),
                    "note": "AFTERFACT has no embedding/LLM cost in this benchmark",
                },
            )

        session = self.session_factory()
        try:
            result = materialize_and_analyse(session, scenario)
            assessments = []
            for did in scenario.candidate_decision_ids:
                row = result["by_decision"][did]
                label = ImpactLabel(row["classification"])
                assessments.append(
                    DecisionAssessment(
                        scenario_id=scenario.scenario_id,
                        decision_id=did,
                        predicted_classification=label,
                        predicted_impacted=impacted_from_label(label),
                        reason_codes=row["reason_codes"],
                        evidence_references=[],
                        execution_metadata={
                            "mode": mode,
                            "analysis_id": result["analysis_id"],
                            "case_id": row.get("case_id"),
                            "uses_production_impact_service": True,
                        },
                    )
                )
            latency = (time.perf_counter() - t0) * 1000.0
            return ScenarioResult(
                scenario_id=scenario.scenario_id,
                approach=self.name.value,
                assessments=assessments,
                latency_ms=latency,
                cost_usd=None,
                metadata={
                    "mode": mode,
                    "uses_pgvector": False,
                    "started_at": started.isoformat(),
                    "analysis_elapsed_ms": result["elapsed_ms"],
                    "notes": result["notes"],
                    "classification_counts": result["classification_counts"],
                    "note": "AFTERFACT has no embedding/LLM cost in this benchmark",
                },
            )
        except Exception as exc:  # noqa: BLE001 — surface as failed assessments
            session.rollback()
            failure = f"afterfact_baseline_error: {exc}"
            assessments = [
                DecisionAssessment(
                    scenario_id=scenario.scenario_id,
                    decision_id=did,
                    predicted_classification=ImpactLabel.UNAFFECTED,
                    predicted_impacted=False,
                    reason_codes=[],
                    evidence_references=[],
                    execution_metadata={"mode": mode},
                    failure=failure,
                )
                for did in scenario.candidate_decision_ids
            ]
            return ScenarioResult(
                scenario_id=scenario.scenario_id,
                approach=self.name.value,
                assessments=assessments,
                latency_ms=(time.perf_counter() - t0) * 1000.0,
                cost_usd=None,
                failure=failure,
                metadata={"mode": mode, "uses_pgvector": False, "started_at": started.isoformat()},
            )
        finally:
            session.close()
