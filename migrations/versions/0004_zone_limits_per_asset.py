"""zone limits per asset

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-29
"""
import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("assets", sa.Column("zone_limits_mm_s", sa.JSON))


def downgrade() -> None:
    with op.batch_alter_table("assets") as batch:
        batch.drop_column("zone_limits_mm_s")
