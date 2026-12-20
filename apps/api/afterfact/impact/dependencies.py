"""Typed dependency edges derived from existing foreign-key relationships."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session


@dataclass(frozen=True)
class DependencyEdge:
    edge_type: str
    source_node_type: str
    source_node_id: UUID
    target_node_type: str
    target_node_id: UUID
    dependency_role: str
    relationship_id: UUID

    def as_dict(self) -> dict[str, Any]:
        return {
            "edge_type": self.edge_type,
            "source_node_type": self.source_node_type,
            "source_node_id": str(self.source_node_id),
            "target_node_type": self.target_node_type,
            "target_node_id": str(self.target_node_id),
            "dependency_role": self.dependency_role,
            "relationship_id": str(self.relationship_id),
        }


def _row_to_edge(row: Any) -> DependencyEdge:
    return DependencyEdge(
        edge_type=row.edge_type,
        source_node_type=row.source_node_type,
        source_node_id=row.source_node_id,
        target_node_type=row.target_node_type,
        target_node_id=row.target_node_id,
        dependency_role=row.dependency_role,
        relationship_id=row.relationship_id,
    )


def list_edges_for_claim(session: Session, assertion_id: UUID) -> list[DependencyEdge]:
    """source_to_claim + claim_to_decision edges involving the assertion."""
    rows = session.execute(
        text(
            """
            SELECT * FROM dependency_edges
            WHERE (edge_type = 'source_to_claim' AND target_node_id = :id)
               OR (edge_type = 'claim_to_decision' AND source_node_id = :id)
            """
        ),
        {"id": assertion_id},
    ).mappings()
    return [_row_to_edge(row) for row in rows]


def decisions_depending_on_claim(session: Session, assertion_id: UUID) -> list[UUID]:
    rows = session.execute(
        text(
            """
            SELECT DISTINCT target_node_id AS decision_id
            FROM dependency_edges
            WHERE edge_type = 'claim_to_decision'
              AND source_node_id = :id
            """
        ),
        {"id": assertion_id},
    )
    return [row.decision_id for row in rows]


def decisions_depending_on_policy_document(
    session: Session, policy_document_id: UUID
) -> list[tuple[UUID, UUID]]:
    """Return (decision_id, policy_version_id) for decisions under the policy document."""
    rows = session.execute(
        text(
            """
            SELECT dr.id AS decision_id, dr.policy_version_id
            FROM decision_records dr
            JOIN policy_versions pv ON pv.id = dr.policy_version_id
            WHERE pv.policy_document_id = :policy_document_id
            """
        ),
        {"policy_document_id": policy_document_id},
    )
    return [(row.decision_id, row.policy_version_id) for row in rows]


def path_for_claim_decision(
    session: Session, assertion_id: UUID, decision_id: UUID
) -> list[dict[str, Any]]:
    """Build source→claim→decision path when relationships exist."""
    rows = session.execute(
        text(
            """
            SELECT * FROM dependency_edges
            WHERE (
                edge_type = 'source_to_claim' AND target_node_id = :assertion_id
            ) OR (
                edge_type = 'claim_to_decision'
                AND source_node_id = :assertion_id
                AND target_node_id = :decision_id
            )
            ORDER BY CASE edge_type
                WHEN 'source_to_claim' THEN 1
                WHEN 'claim_to_decision' THEN 2
                ELSE 3
            END
            """
        ),
        {"assertion_id": assertion_id, "decision_id": decision_id},
    ).mappings()
    return [_row_to_edge(row).as_dict() for row in rows]


def path_for_policy_decision(
    session: Session, policy_version_id: UUID, decision_id: UUID
) -> list[dict[str, Any]]:
    rows = session.execute(
        text(
            """
            SELECT * FROM dependency_edges
            WHERE edge_type = 'policy_to_decision'
              AND source_node_id = :policy_version_id
              AND target_node_id = :decision_id
            """
        ),
        {"policy_version_id": policy_version_id, "decision_id": decision_id},
    ).mappings()
    return [_row_to_edge(row).as_dict() for row in rows]
