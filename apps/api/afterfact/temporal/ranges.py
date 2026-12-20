"""Helpers for closed-open timestamptz ranges."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy.dialects.postgresql import Range


def ensure_aware_utc(value: datetime) -> datetime:
    """Require timezone-aware datetimes and normalise to UTC."""
    if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
        msg = "timestamps must be timezone-aware"
        raise ValueError(msg)
    return value.astimezone(UTC)


def closed_open_range(
    lower: datetime,
    upper: datetime | None = None,
) -> Range[datetime]:
    """Build a PostgreSQL closed-open `[lower, upper)` timestamptz range."""
    lower_utc = ensure_aware_utc(lower)
    upper_utc = ensure_aware_utc(upper) if upper is not None else None
    if upper_utc is not None and upper_utc <= lower_utc:
        msg = "range upper bound must be greater than lower bound"
        raise ValueError(msg)
    return Range(lower_utc, upper_utc, bounds="[)")
