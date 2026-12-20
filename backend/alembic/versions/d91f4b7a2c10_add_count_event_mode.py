"""Separate NEW and CURRENT static count events.

Revision ID: d91f4b7a2c10
Revises: c5e7a1d9b203
"""
from alembic import op
import sqlalchemy as sa

revision = "d91f4b7a2c10"
down_revision = "c5e7a1d9b203"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "count_events",
        sa.Column("count_mode", sa.String(length=20), nullable=False, server_default="CURRENT"),
    )
    op.create_check_constraint(
        "ck_count_event_mode_valid",
        "count_events",
        "count_mode IN ('NEW', 'CURRENT')",
    )
    op.alter_column("count_events", "count_mode", server_default=None)


def downgrade() -> None:
    op.drop_constraint("ck_count_event_mode_valid", "count_events", type_="check")
    op.drop_column("count_events", "count_mode")
