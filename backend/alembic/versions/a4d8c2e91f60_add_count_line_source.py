"""record how each static count line was captured

Revision ID: a4d8c2e91f60
Revises: 6c4e8a1f2d90
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a4d8c2e91f60"
down_revision: str | None = "6c4e8a1f2d90"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "count_event_lines",
        sa.Column("source", sa.String(length=20), nullable=False, server_default="MANUAL"),
    )
    op.alter_column("count_event_lines", "source", server_default=None)


def downgrade() -> None:
    op.drop_column("count_event_lines", "source")
