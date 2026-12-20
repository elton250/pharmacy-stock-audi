"""add payment method to operating expenses
Revision ID: 6c4e8a1f2d90
Revises: 9b31d7a4c6e2
"""
from collections.abc import Sequence
import sqlalchemy as sa
from alembic import op

revision: str = "6c4e8a1f2d90"
down_revision: str | None = "9b31d7a4c6e2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "operating_expenses",
        sa.Column("payment_method", sa.String(length=20), nullable=False, server_default="CASH"),
    )
    op.alter_column("operating_expenses", "payment_method", server_default=None)


def downgrade() -> None:
    op.drop_column("operating_expenses", "payment_method")
