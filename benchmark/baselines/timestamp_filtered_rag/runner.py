"""Timestamp-filtered RAG — historical + current temporal retrieval views."""

from __future__ import annotations

from typing import Any

from sqlalchemy.engine import Engine

from benchmark.baselines.base import ApproachName
from benchmark.baselines.rag_common import (
    embed_texts,
    format_chunks,
    live_adjudicate,
    mock_adjudicate,
    rag_config,
)
from benchmark.contract import ScenarioResult
from benchmark.generator.models import Scenario
from benchmark.retrieval.chunks import scenario_chunks
from benchmark.retrieval.store import lexical_fallback_search, timestamp_filtered_search


class TimestampFilteredRagBaseline:
    name = ApproachName.TIMESTAMP_FILTERED_RAG

    def __init__(self, engine: Engine | None = None, *, chunk_cache: dict[str, Any] | None = None):
        self.engine = engine
        self.chunk_cache = chunk_cache if chunk_cache is not None else {}

    def run_scenario(self, scenario: Scenario, *, mode: str) -> ScenarioResult:
        cfg = rag_config()
        chunks = scenario_chunks(scenario)
        self.chunk_cache[scenario.scenario_id] = chunks
        query = (
            f"{scenario.changed_fact.description} {scenario.changed_fact.trigger_type} "
            f"{scenario.description}"
        )

        # Use first candidate's temporal cutoffs as representative for scenario-level retrieval
        # then re-label historical/current for adjudication; per-decision filters applied in live path.
        d0 = scenario.decisions[0]

        if mode == "mock" or self.engine is None:
            historical = lexical_fallback_search(
                chunks,
                query=query,
                top_k=cfg["top_k"],
                recorded_cutoff=d0.known_at,
                valid_at=d0.valid_at,
            )
            current = lexical_fallback_search(
                chunks,
                query=query,
                top_k=cfg["top_k"],
                recorded_cutoff=scenario.analysis_timestamp,
                valid_at=d0.valid_at,
            )
            # Merge unique for mock adjudicator input, preserving labels in metadata
            merged = {c.chunk_id: c for c in historical + current}
            assessments, meta = mock_adjudicate(
                scenario, approach=self.name.value, chunks=list(merged.values())
            )
            return ScenarioResult(
                scenario_id=scenario.scenario_id,
                approach=self.name.value,
                assessments=assessments,
                latency_ms=float(meta["latency_ms"]),
                cost_usd=None,
                metadata={
                    **meta,
                    "retrieval": "lexical_mock",
                    "temporal_filter": True,
                    "historical_count": len(historical),
                    "current_count": len(current),
                },
            )

        vectors, _tok = embed_texts([query], mode=mode)
        assert vectors is not None
        # Build evidence with both views for each candidate decision
        blocks: list[str] = []
        allowed: set[str] = set()
        for decision in scenario.decisions:
            if decision.decision_id not in scenario.candidate_decision_ids:
                continue
            hist, curr = timestamp_filtered_search(
                self.engine,
                scenario_id=scenario.scenario_id,
                query_embedding=vectors[0],
                top_k=cfg["top_k"],
                known_at=decision.known_at,
                valid_at=decision.valid_at,
                analysis_timestamp=scenario.analysis_timestamp,
            )
            blocks.append(
                f"## candidate_decision_id={decision.decision_id}\n"
                f"known_at={decision.known_at.isoformat()} valid_at={decision.valid_at.isoformat()}\n"
                + format_chunks("historical_evidence", hist)
                + "\n"
                + format_chunks("current_evidence", curr)
            )
            for c in hist + curr:
                allowed.add(c.chunk_id)
                if c.assertion_id:
                    allowed.add(c.assertion_id)

        assessments, meta = live_adjudicate(
            scenario,
            approach=self.name.value,
            evidence_blocks=blocks,
            allowed_evidence_ids=allowed,
        )
        return ScenarioResult(
            scenario_id=scenario.scenario_id,
            approach=self.name.value,
            assessments=assessments,
            latency_ms=float(meta["latency_ms"]),
            cost_usd=meta.get("cost_usd"),
            failure=meta.get("failure"),
            metadata={
                **meta,
                "retrieval": "pgvector_timestamp_filtered",
                "temporal_filter": True,
                "historical_and_current_views": True,
            },
        )
