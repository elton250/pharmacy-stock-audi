"""add payment method to medicine sales
Revision ID: 9b31d7a4c6e2
Revises: f7a2c9d41e63
"""
from collections.abc import Sequence
import sqlalchemy as sa
from alembic import op

revision: str = "9b31d7a4c6e2"
down_revision: str | None = "f7a2c9d41e63"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "medicine_sales",
        sa.Column("payment_method", sa.String(length=20), nullable=False, server_default="CASH"),
    )
    op.alter_column("medicine_sales", "payment_method", server_default=None)


def downgrade() -> None:
    op.drop_column("medicine_sales", "payment_method")
