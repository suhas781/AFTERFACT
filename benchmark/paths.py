"""Filesystem locations for ATIB-100 artefacts."""

from __future__ import annotations

from pathlib import Path

BENCHMARK_ROOT = Path(__file__).resolve().parent
REPO_ROOT = BENCHMARK_ROOT.parent

DATASETS_DIR = BENCHMARK_ROOT / "datasets"
GROUND_TRUTH_DIR = BENCHMARK_ROOT / "ground_truth"
RESULTS_DIR = BENCHMARK_ROOT / "results"
REPORTS_DIR = BENCHMARK_ROOT / "reports"
PROMPT_INJECTION_DIR = BENCHMARK_ROOT / "prompt_injection"

DATASET_JSONL = DATASETS_DIR / "atib_100.jsonl"
GROUND_TRUTH_JSONL = GROUND_TRUTH_DIR / "atib_100_ground_truth.jsonl"
MANIFEST_JSON = DATASETS_DIR / "manifest.json"
