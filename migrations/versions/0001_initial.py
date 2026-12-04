"""initial schema: assets, readings, findings

Revision ID: 0001
Revises:
Create Date: 2026-12-01
"""
import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "assets",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(64), nullable=False, unique=True),
        sa.Column("location", sa.String(128), nullable=False, server_default=""),
        sa.Column("machine_group", sa.String(16), nullable=False, server_default="group2"),
        sa.Column("foundation", sa.String(16), nullable=False, server_default="rigid"),
        sa.Column("shaft_hz", sa.Float, nullable=False),
        sa.Column("bearing_elements", sa.Integer),
        sa.Column("bearing_ball_mm", sa.Float),
        sa.Column("bearing_pitch_mm", sa.Float),
        sa.Column("bearing_contact_deg", sa.Float, nullable=False, server_default="0"),
        sa.Column("baseline", sa.JSON),
        sa.Column("baseline_built_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_table(
        "readings",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("asset_id", sa.Integer,
                  sa.ForeignKey("assets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("ts", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sample_rate_hz", sa.Float, nullable=False),
        sa.Column("sample_count", sa.Integer, nullable=False),
        sa.Column("shaft_hz", sa.Float, nullable=False),
        sa.Column("features", sa.JSON, nullable=False),
        sa.Column("velocity_rms_mm_s", sa.Float, nullable=False),
        sa.Column("zone", sa.String(1), nullable=False),
        sa.Column("anomaly_score", sa.Float),
        sa.Column("health_index", sa.Integer, nullable=False),
    )
    op.create_index("ix_readings_asset_ts", "readings", ["asset_id", "ts"])
    op.create_table(
        "findings",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("asset_id", sa.Integer,
                  sa.ForeignKey("assets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("reading_id", sa.Integer,
                  sa.ForeignKey("readings.id", ondelete="CASCADE"), nullable=False),
        sa.Column("ts", sa.DateTime(timezone=True), nullable=False),
        sa.Column("code", sa.String(32), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False),
        sa.Column("message", sa.String(255), nullable=False),
        sa.Column("acknowledged", sa.Boolean, nullable=False, server_default=sa.false()),
    )
    op.create_index("ix_findings_asset_ack", "findings", ["asset_id", "acknowledged"])


def downgrade() -> None:
    op.drop_index("ix_findings_asset_ack", table_name="findings")
    op.drop_table("findings")
    op.drop_index("ix_readings_asset_ts", table_name="readings")
    op.drop_table("readings")
    op.drop_table("assets")
