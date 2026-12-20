"""Static RAG baseline — semantic retrieval without temporal filters."""

from __future__ import annotations

from typing import Any

from sqlalchemy.engine import Engine

from benchmark.baselines.base import ApproachName
from benchmark.baselines.rag_common import (
    format_chunks,
    live_adjudicate,
    mock_adjudicate,
    rag_config,
)
from benchmark.contract import ScenarioResult
from benchmark.generator.models import Scenario
from benchmark.retrieval.chunks import scenario_chunks
from benchmark.retrieval.store import lexical_fallback_search, static_similarity_search


class StaticRagBaseline:
    name = ApproachName.STATIC_RAG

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

        if mode == "mock" or self.engine is None:
            retrieved = lexical_fallback_search(chunks, query=query, top_k=cfg["top_k"])
            assessments, meta = mock_adjudicate(
                scenario, approach=self.name.value, chunks=retrieved
            )
            return ScenarioResult(
                scenario_id=scenario.scenario_id,
                approach=self.name.value,
                assessments=assessments,
                latency_ms=float(meta["latency_ms"]),
                cost_usd=None,
                metadata={**meta, "retrieval": "lexical_mock", "temporal_filter": False},
            )

        # Live: require pre-indexed embeddings in pgvector.
        # Query embedding for the change description.
        from benchmark.baselines.rag_common import embed_texts

        vectors, _tok = embed_texts([query], mode=mode)
        assert vectors is not None
        retrieved = static_similarity_search(
            self.engine,
            scenario_id=scenario.scenario_id,
            query_embedding=vectors[0],
            top_k=cfg["top_k"],
        )
        blocks = [format_chunks("static_retrieval", retrieved)]
        allowed = {c.chunk_id for c in retrieved} | {
            c.assertion_id for c in retrieved if c.assertion_id
        }
        assessments, meta = live_adjudicate(
            scenario,
            approach=self.name.value,
            evidence_blocks=blocks,
            allowed_evidence_ids={x for x in allowed if x},
        )
        failure = meta.get("failure")
        return ScenarioResult(
            scenario_id=scenario.scenario_id,
            approach=self.name.value,
            assessments=assessments,
            latency_ms=float(meta["latency_ms"]),
            cost_usd=meta.get("cost_usd"),
            failure=failure,
            metadata={**meta, "retrieval": "pgvector_static", "temporal_filter": False},
        )
