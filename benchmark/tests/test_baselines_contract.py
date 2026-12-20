"""Baseline contract tests (mock / non-scoring)."""

from __future__ import annotations

from benchmark.baselines.rag_common import mock_adjudicate, rag_config
from benchmark.baselines.static_rag.runner import StaticRagBaseline
from benchmark.baselines.timestamp_filtered_rag.runner import TimestampFilteredRagBaseline
from benchmark.generator.generate import DEFAULT_SEED, build_scenarios
from benchmark.retrieval.chunks import scenario_chunks
from benchmark.retrieval.store import lexical_fallback_search


def test_rag_configs_identical() -> None:
    cfg = rag_config()
    assert cfg["temperature"] == 0.0
    assert cfg["top_k"] >= 1
    assert cfg["prompt_version"]


def test_static_rag_mock_returns_five() -> None:
    scenario = build_scenarios(seed=DEFAULT_SEED, count=100)[0]
    result = StaticRagBaseline().run_scenario(scenario, mode="mock")
    assert len(result.assessments) == 5
    assert {a.decision_id for a in result.assessments} == set(scenario.candidate_decision_ids)
    assert result.metadata.get("temporal_filter") is False
    assert result.metadata.get("non_scoring") is True


def test_timestamp_filtered_mock_uses_both_views() -> None:
    scenario = build_scenarios(seed=DEFAULT_SEED, count=100)[0]
    result = TimestampFilteredRagBaseline().run_scenario(scenario, mode="mock")
    assert result.metadata.get("temporal_filter") is True
    assert "historical_count" in result.metadata
    assert "current_count" in result.metadata
    assert len(result.assessments) == 5


def test_static_retrieval_has_no_time_filter() -> None:
    scenario = build_scenarios(seed=DEFAULT_SEED, count=100)[0]
    chunks = scenario_chunks(scenario)
    # Lexical without cutoffs returns more or equal than with early cutoff
    all_hits = lexical_fallback_search(chunks, query="bank correction", top_k=50)
    early = scenario.decisions[0].known_at
    filtered = lexical_fallback_search(
        chunks, query="bank correction", top_k=50, recorded_cutoff=early
    )
    assert len(all_hits) >= len(filtered)


def test_mock_adjudicate_failure_field_absent_on_success() -> None:
    scenario = build_scenarios(seed=DEFAULT_SEED, count=100)[0]
    chunks = scenario_chunks(scenario)
    retrieved = lexical_fallback_search(chunks, query="correction", top_k=5)
    assessments, meta = mock_adjudicate(scenario, approach="static_rag", chunks=retrieved)
    assert all(a.failure is None for a in assessments)
    assert meta["non_scoring"] is True
