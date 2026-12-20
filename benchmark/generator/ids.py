"""Deterministic UUID helpers for ATIB scenario construction."""

from __future__ import annotations

from uuid import UUID, uuid5

ATIB_NAMESPACE = UUID("6ba7b810-9dad-11d1-80b4-00c04fd430c8")


def sid(scenario_id: str, role: str) -> str:
    """Stable UUID string derived from scenario id + role."""
    return str(uuid5(ATIB_NAMESPACE, f"{scenario_id}:{role}"))


def content_hash(scenario_id: str, role: str) -> str:
    raw = uuid5(ATIB_NAMESPACE, f"hash:{scenario_id}:{role}").hex
    return raw * 2  # 64 hex chars
