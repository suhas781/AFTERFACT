"""Build evidence chunks from ATIB scenarios for RAG indexing."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime

from benchmark.generator.models import Scenario


@dataclass(frozen=True)
class EvidenceChunk:
    chunk_id: str
    scenario_id: str
    source_version_id: str
    assertion_id: str | None
    decision_id: str | None
    subject_key: str | None
    predicate: str | None
    valid_from: datetime | None
    valid_to: datetime | None
    recorded_at: datetime | None
    content: str
    content_hash: str


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def scenario_chunks(scenario: Scenario) -> list[EvidenceChunk]:
    chunks: list[EvidenceChunk] = []
    sources = {s.source_version_id: s for s in scenario.sources}
    for assertion in scenario.assertions:
        source = sources.get(assertion.source_version_id)
        body = source.content_text if source else ""
        content = (
            f"assertion_id={assertion.assertion_id}\n"
            f"subject={assertion.subject_key}\n"
            f"predicate={assertion.predicate}\n"
            f"value={assertion.object_value}\n"
            f"valid_from={assertion.valid_from.isoformat()}\n"
            f"valid_to={assertion.valid_to.isoformat() if assertion.valid_to else 'null'}\n"
            f"recorded_at={assertion.recorded_at.isoformat()}\n"
            f"status={assertion.status}\n"
            f"source_text={body}"
        )
        chunks.append(
            EvidenceChunk(
                chunk_id=f"{scenario.scenario_id}:{assertion.assertion_id}",
                scenario_id=scenario.scenario_id,
                source_version_id=assertion.source_version_id,
                assertion_id=assertion.assertion_id,
                decision_id=None,
                subject_key=assertion.subject_key,
                predicate=assertion.predicate,
                valid_from=assertion.valid_from,
                valid_to=assertion.valid_to,
                recorded_at=assertion.recorded_at,
                content=content,
                content_hash=_hash(content),
            )
        )
    for decision in scenario.decisions:
        content = (
            f"decision_id={decision.decision_id}\n"
            f"subject={decision.subject_key}\n"
            f"valid_at={decision.valid_at.isoformat()}\n"
            f"known_at={decision.known_at.isoformat()}\n"
            f"decision_time={decision.decision_time.isoformat()}\n"
            f"evidence={','.join(decision.evidence_assertion_ids)}\n"
            f"outcome={decision.outcome}\n"
            f"policy_version_id={decision.policy_version_id}"
        )
        chunks.append(
            EvidenceChunk(
                chunk_id=f"{scenario.scenario_id}:{decision.decision_id}",
                scenario_id=scenario.scenario_id,
                source_version_id="",
                assertion_id=None,
                decision_id=decision.decision_id,
                subject_key=decision.subject_key,
                predicate=None,
                valid_from=None,
                valid_to=None,
                recorded_at=decision.known_at,
                content=content,
                content_hash=_hash(content),
            )
        )
    # Changed-fact summary chunk
    cf = scenario.changed_fact
    content = (
        f"changed_fact trigger_type={cf.trigger_type}\n"
        f"description={cf.description}\n"
        f"trigger_assertion_id={cf.trigger_assertion_id}\n"
        f"related_assertion_id={cf.related_assertion_id}\n"
        f"trigger_policy_version_id={cf.trigger_policy_version_id}\n"
        f"analysis_timestamp={scenario.analysis_timestamp.isoformat()}"
    )
    chunks.append(
        EvidenceChunk(
            chunk_id=f"{scenario.scenario_id}:changed_fact",
            scenario_id=scenario.scenario_id,
            source_version_id="",
            assertion_id=cf.trigger_assertion_id or cf.related_assertion_id,
            decision_id=None,
            subject_key=cf.subject_key,
            predicate=cf.predicate,
            valid_from=None,
            valid_to=None,
            recorded_at=scenario.analysis_timestamp,
            content=content,
            content_hash=_hash(content),
        )
    )
    return chunks
