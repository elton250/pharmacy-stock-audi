"""Add one daily Cash/Lipa Namba sales summary per business date.

Revision ID: e6a2c8f41b90
Revises: d91f4b7a2c10
"""
from alembic import op
import sqlalchemy as sa

revision = "e6a2c8f41b90"
down_revision = "d91f4b7a2c10"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "daily_sales_summaries",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("business_date", sa.Date(), nullable=False),
        sa.Column("cash_sales", sa.Numeric(14, 2), nullable=False),
        sa.Column("lipa_namba_sales", sa.Numeric(14, 2), nullable=False),
        sa.Column("notes", sa.String(500), nullable=True),
        sa.Column("recorded_by", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("cash_sales >= 0", name="ck_daily_sales_cash_nonnegative"),
        sa.CheckConstraint("lipa_namba_sales >= 0", name="ck_daily_sales_lipa_nonnegative"),
        sa.ForeignKeyConstraint(["recorded_by"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_daily_sales_business_date",
        "daily_sales_summaries",
        ["business_date"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ix_daily_sales_business_date", table_name="daily_sales_summaries")
    op.drop_table("daily_sales_summaries")
