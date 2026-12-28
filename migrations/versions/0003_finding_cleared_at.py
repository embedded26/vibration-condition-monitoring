"""record when a finding stopped being detected

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-28
"""
import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("findings", sa.Column("cleared_at", sa.DateTime(timezone=True)))


def downgrade() -> None:
    op.drop_column("findings", "cleared_at")
