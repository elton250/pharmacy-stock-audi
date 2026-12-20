"""Persist Sage-style stock audit quantities.

Revision ID: c5e7a1d9b203
Revises: a4d8c2e91f60
"""
from alembic import op
import sqlalchemy as sa

revision = "c5e7a1d9b203"
down_revision = "a4d8c2e91f60"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("stock_audit_items", sa.Column("old_items", sa.Numeric(14, 3), nullable=False, server_default="0"))
    op.add_column("stock_audit_items", sa.Column("new_items", sa.Numeric(14, 3), nullable=False, server_default="0"))
    op.add_column("stock_audit_items", sa.Column("total_items", sa.Numeric(14, 3), nullable=False, server_default="0"))
    op.add_column("stock_audit_items", sa.Column("sold_items", sa.Numeric(14, 3), nullable=True))
    op.alter_column("stock_audit_items", "old_items", server_default=None)
    op.alter_column("stock_audit_items", "new_items", server_default=None)
    op.alter_column("stock_audit_items", "total_items", server_default=None)


def downgrade() -> None:
    op.drop_column("stock_audit_items", "sold_items")
    op.drop_column("stock_audit_items", "total_items")
    op.drop_column("stock_audit_items", "new_items")
    op.drop_column("stock_audit_items", "old_items")
