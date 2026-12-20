"""Shared baseline protocol."""

from __future__ import annotations

from enum import StrEnum
from typing import Protocol

from benchmark.contract import ScenarioResult
from benchmark.generator.models import Scenario


class ApproachName(StrEnum):
    STATIC_RAG = "static_rag"
    TIMESTAMP_FILTERED_RAG = "timestamp_filtered_rag"
    AFTERFACT = "afterfact"


class BaselineRunner(Protocol):
    name: ApproachName

    def run_scenario(self, scenario: Scenario, *, mode: str) -> ScenarioResult:
        """Return assessments for all five candidate decisions."""
        ...
