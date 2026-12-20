"""Canonical JSON serialisation and SHA-256 helpers."""

from __future__ import annotations

import hashlib
import json
from typing import Any


def canonical_json_bytes(value: Any) -> bytes:
    """Serialise value as deterministic UTF-8 JSON (sorted keys, no extra whitespace)."""
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    ).encode("utf-8")


def sha256_hex(data: bytes) -> str:
    """Return lowercase hex SHA-256 digest."""
    return hashlib.sha256(data).hexdigest()


def sha256_canonical(value: Any) -> str:
    """Hash the canonical JSON encoding of value."""
    return sha256_hex(canonical_json_bytes(value))
