"""Baseline schema — no business-domain tables yet.

Revision ID: 20261220_0001
Revises:
Create Date: 2026-12-20

Establishes Alembic version tracking only. Temporal evidence and domain
tables are intentionally deferred to a later R1 task.
"""

from collections.abc import Sequence

revision: str = "20261220_0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """No-op baseline: proves migration plumbing without creating domain tables."""
    pass


def downgrade() -> None:
    """No-op baseline downgrade."""
    pass
