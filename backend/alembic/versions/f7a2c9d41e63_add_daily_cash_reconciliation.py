"""add daily cash reconciliation
Revision ID: f7a2c9d41e63
Revises: d4a8b71c2e90
"""
from collections.abc import Sequence
import sqlalchemy as sa
from alembic import op

revision: str = "f7a2c9d41e63"
down_revision: str | None = "d4a8b71c2e90"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

def upgrade() -> None:
    op.create_table(
        "daily_cash_reconciliations",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("business_date", sa.Date(), nullable=False),
        sa.Column("opening_cash", sa.Numeric(14, 2), nullable=False),
        sa.Column("cash_sales", sa.Numeric(14, 2), nullable=False),
        sa.Column("cash_expenses", sa.Numeric(14, 2), nullable=False),
        sa.Column("other_cash_in", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("actual_cash", sa.Numeric(14, 2), nullable=False),
        sa.Column("notes", sa.String(500)),
        sa.Column("recorded_by", sa.BigInteger()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("opening_cash >= 0"),
        sa.CheckConstraint("cash_sales >= 0"),
        sa.CheckConstraint("cash_expenses >= 0"),
        sa.CheckConstraint("other_cash_in >= 0"),
        sa.CheckConstraint("actual_cash >= 0"),
        sa.ForeignKeyConstraint(["recorded_by"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_cash_reconciliation_date", "daily_cash_reconciliations", ["business_date"], unique=True)

def downgrade() -> None:
    op.drop_index("ix_cash_reconciliation_date", table_name="daily_cash_reconciliations")
    op.drop_table("daily_cash_reconciliations")
