"""Orchestrate ATIB-100 benchmark runs (mock / live / full)."""

from __future__ import annotations

import csv
import json
import os
import subprocess
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session, sessionmaker

from benchmark import DATASET_VERSION, GENERATOR_VERSION, PROMPT_VERSION
from benchmark.baselines.afterfact.runner import AfterfactBaseline
from benchmark.baselines.rag_common import embed_texts, rag_config
from benchmark.baselines.static_rag.runner import StaticRagBaseline
from benchmark.baselines.timestamp_filtered_rag.runner import TimestampFilteredRagBaseline
from benchmark.contract import DecisionAssessment, GroundTruthRecord
from benchmark.evaluators.cost import cost_config_snapshot, indexing_cost_usd
from benchmark.evaluators.metrics import aggregate_run_metrics, evaluate_assessments, scenario_exact_match
from benchmark.generator.models import Scenario
from benchmark.paths import (
    DATASET_JSONL,
    GROUND_TRUTH_JSONL,
    MANIFEST_JSON,
    REPORTS_DIR,
    RESULTS_DIR,
)
from benchmark.retrieval.chunks import scenario_chunks
from benchmark.retrieval.store import (
    benchmark_database_url,
    create_engine_for_benchmark,
    ensure_benchmark_database,
    init_rag_schema,
    upsert_chunks,
)
from benchmark.validate import validate_dataset


def _git_commit() -> str | None:
    try:
        return (
            subprocess.check_output(
                ["git", "rev-parse", "HEAD"],
                cwd=Path(__file__).resolve().parents[1],
                stderr=subprocess.DEVNULL,
                text=True,
            ).strip()
            or None
        )
    except (subprocess.CalledProcessError, FileNotFoundError, OSError):
        return None


def load_scenarios(path: Path = DATASET_JSONL) -> list[Scenario]:
    rows: list[Scenario] = []
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(Scenario.model_validate(json.loads(line)))
    return rows


def load_ground_truth(path: Path = GROUND_TRUTH_JSONL) -> dict[str, GroundTruthRecord]:
    out: dict[str, GroundTruthRecord] = {}
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rec = GroundTruthRecord.model_validate(json.loads(line))
                out[rec.scenario_id] = rec
    return out


def _prepare_benchmark_db(*, mode: str) -> tuple[Any, sessionmaker[Session] | None]:
    """Return (rag_engine_or_None, afterfact_session_factory_or_None)."""
    if mode == "mock":
        # Prefer DB for AFTERFACT even in mock if available; RAG uses lexical mock.
        try:
            url = ensure_benchmark_database()
            os.environ["DATABASE_URL"] = url
            from afterfact.core.config import get_settings
            from afterfact.db.session import reset_engine

            get_settings.cache_clear()
            reset_engine()
            from alembic import command
            from alembic.config import Config

            repo = Path(__file__).resolve().parents[1]
            cfg = Config(str(repo / "alembic.ini"))
            cfg.set_main_option("script_location", str(repo / "migrations"))
            command.upgrade(cfg, "head")
            engine = create_engine_for_benchmark(url)
            init_rag_schema(engine, dimensions=rag_config()["embedding_dimensions"])
            factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
            return engine, factory
        except Exception:  # noqa: BLE001
            return None, None

    url = ensure_benchmark_database()
    os.environ["DATABASE_URL"] = url
    from afterfact.core.config import get_settings
    from afterfact.db.session import reset_engine

    get_settings.cache_clear()
    reset_engine()
    from alembic import command
    from alembic.config import Config

    repo = Path(__file__).resolve().parents[1]
    cfg = Config(str(repo / "alembic.ini"))
    cfg.set_main_option("script_location", str(repo / "migrations"))
    command.upgrade(cfg, "head")
    engine = create_engine_for_benchmark(url)
    init_rag_schema(engine, dimensions=rag_config()["embedding_dimensions"])
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    return engine, factory


def _index_scenarios_for_rag(
    engine: Any,
    scenarios: list[Scenario],
    *,
    mode: str,
) -> dict[str, Any]:
    cfg = rag_config()
    all_chunks = []
    for scenario in scenarios:
        all_chunks.extend(scenario_chunks(scenario))
    embeddings = None
    emb_tokens = None
    if mode == "live":
        texts = [c.content for c in all_chunks]
        embeddings, emb_tokens = embed_texts(texts, mode=mode)
    count = upsert_chunks(
        engine,
        all_chunks,
        embeddings=embeddings,
        embedding_model=cfg["embedding_model"] if embeddings else None,
        dimensions=cfg["embedding_dimensions"],
    )
    idx_cost, idx_note = indexing_cost_usd(embedding_tokens=emb_tokens)
    return {
        "chunk_count": count,
        "embedding_tokens": emb_tokens,
        "indexing_cost_usd": idx_cost,
        "indexing_cost_note": idx_note,
    }


def run_benchmark(
    *,
    mode: str,
    limit: int | None = None,
    full: bool = False,
    approaches: list[str] | None = None,
) -> dict[str, Any]:
    if mode not in {"mock", "live"}:
        raise ValueError("mode must be mock or live")
    if mode == "live" and full is False and limit is None:
        raise ValueError("live run requires --limit N or --full")
    if mode == "live" and full and not os.environ.get("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY required for --mode live --full")

    validate_dataset()
    scenarios = load_scenarios()
    ground_truth = load_ground_truth()
    if limit is not None:
        scenarios = scenarios[:limit]
    elif not full and mode == "mock":
        scenarios = scenarios[:3]

    approach_names = approaches or [
        "static_rag",
        "timestamp_filtered_rag",
        "afterfact",
    ]
    run_id = str(uuid.uuid4())
    started = datetime.now(tz=UTC)
    engine, session_factory = _prepare_benchmark_db(mode=mode)

    index_meta: dict[str, Any] = {}
    if engine is not None and mode == "live" and any("rag" in a for a in approach_names):
        index_meta = _index_scenarios_for_rag(engine, scenarios, mode=mode)
    elif mode == "mock":
        index_meta = {"skipped": True, "reason": "mock_uses_lexical_retrieval"}

    runners = {
        "static_rag": StaticRagBaseline(engine=engine if mode == "live" else None),
        "timestamp_filtered_rag": TimestampFilteredRagBaseline(
            engine=engine if mode == "live" else None
        ),
        "afterfact": AfterfactBaseline(session_factory=session_factory),
    }

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    run_dir = RESULTS_DIR / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    per_case_rows: list[dict[str, Any]] = []
    per_scenario_rows: list[dict[str, Any]] = []
    failures: list[str] = []
    approach_summaries: dict[str, Any] = {}

    for approach in approach_names:
        runner = runners[approach]
        scenario_metrics: list[dict[str, Any]] = []
        completed = 0
        failed = 0
        for scenario in scenarios:
            gt = ground_truth[scenario.scenario_id]
            result = runner.run_scenario(scenario, mode=mode)
            metrics = evaluate_assessments(
                predictions=result.assessments,
                ground_truth=gt.assessments,
                scenario_id=scenario.scenario_id,
            )
            exact = scenario_exact_match(result.assessments, gt.assessments)
            metrics["scenario_exact_match"] = exact
            metrics["latency_ms"] = result.latency_ms
            metrics["approach"] = approach
            scenario_metrics.append(metrics)
            if result.failure:
                failed += 1
                failures.append(f"{approach}/{scenario.scenario_id}: {result.failure}")
            else:
                completed += 1
            per_scenario_rows.append(
                {
                    "run_id": run_id,
                    "approach": approach,
                    "scenario_id": scenario.scenario_id,
                    "latency_ms": result.latency_ms,
                    "cost_usd": result.cost_usd,
                    "misclassification_rate_pct": metrics["misclassification_rate_pct"],
                    "scenario_exact_match": exact,
                    "failure": result.failure,
                }
            )
            for assessment in result.assessments:
                gt_item = next(a for a in gt.assessments if a.decision_id == assessment.decision_id)
                per_case_rows.append(
                    {
                        "run_id": run_id,
                        "approach": approach,
                        "scenario_id": scenario.scenario_id,
                        "decision_id": assessment.decision_id,
                        "predicted": assessment.predicted_classification.value,
                        "expected": gt_item.expected_classification.value,
                        "correct": (
                            assessment.failure is None
                            and assessment.predicted_classification
                            == gt_item.expected_classification
                        ),
                        "failure": assessment.failure,
                    }
                )
        agg = aggregate_run_metrics(scenario_metrics)
        approach_summaries[approach] = {
            **agg,
            "completed_scenarios": completed,
            "failed_scenarios": failed,
            "scoring": mode == "live" and full,
            "non_scoring_mock": mode == "mock",
        }

    finished = datetime.now(tz=UTC)
    manifest = {
        "run_id": run_id,
        "dataset_version": DATASET_VERSION,
        "generator_version": GENERATOR_VERSION,
        "dataset_checksum": json.loads(MANIFEST_JSON.read_text(encoding="utf-8")).get("sha256"),
        "seed": json.loads(MANIFEST_JSON.read_text(encoding="utf-8")).get("seed"),
        "git_commit": _git_commit(),
        "mode": mode,
        "full": full,
        "scoring_run": mode == "live" and full,
        "prompt_version": PROMPT_VERSION,
        "rag_config": rag_config(),
        "cost_config": cost_config_snapshot(),
        "indexing": index_meta,
        "benchmark_database_url_host": benchmark_database_url().split("@")[-1],
        "started_at": started.isoformat(),
        "finished_at": finished.isoformat(),
        "scenarios_attempted": len(scenarios),
        "approaches": approach_names,
        "declaration": (
            "Mock runs are non-scoring. Only complete live --full runs may populate "
            "public X/Y placeholders."
        ),
    }
    summary = {
        "run_id": run_id,
        "mode": mode,
        "scoring_run": manifest["scoring_run"],
        "approaches": approach_summaries,
        "failures_count": len(failures),
    }

    (run_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (run_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (run_dir / "retrieval_metrics.json").write_text(
        json.dumps({"indexing": index_meta, "note": "retrieval recall@k NOT_RUN without labels"}, indent=2)
        + "\n",
        encoding="utf-8",
    )
    (run_dir / "failures.md").write_text(
        "# Failures\n\n"
        + ("\n".join(f"- {f}" for f in failures) if failures else "_None_\n")
        + "\n",
        encoding="utf-8",
    )

    with (run_dir / "per_case.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=[
                "run_id",
                "approach",
                "scenario_id",
                "decision_id",
                "predicted",
                "expected",
                "correct",
                "failure",
            ],
        )
        writer.writeheader()
        writer.writerows(per_case_rows)

    with (run_dir / "per_scenario.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=[
                "run_id",
                "approach",
                "scenario_id",
                "latency_ms",
                "cost_usd",
                "misclassification_rate_pct",
                "scenario_exact_match",
                "failure",
            ],
        )
        writer.writeheader()
        writer.writerows(per_scenario_rows)

    # Copy pointer for latest mock/live non-scoring
    latest = REPORTS_DIR / f"latest_{mode}.json"
    latest.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    return {"manifest": manifest, "summary": summary, "run_dir": str(run_dir)}
