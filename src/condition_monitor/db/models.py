"""ORM models: assets (machines), readings (feature sets) and findings (alerts)."""

from datetime import UTC, datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from condition_monitor.db.base import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


class Asset(Base):
    __tablename__ = "assets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    location: Mapped[str] = mapped_column(String(128), default="", nullable=False)
    machine_group: Mapped[str] = mapped_column(String(16), default="group2", nullable=False)
    foundation: Mapped[str] = mapped_column(String(16), default="rigid", nullable=False)
    # Zone boundaries of this machine, if the ones of its class do not suit it.
    zone_limits_mm_s: Mapped[list[float] | None] = mapped_column(JSON(none_as_null=True))
    shaft_hz: Mapped[float] = mapped_column(Float, nullable=False)
    bearing_elements: Mapped[int | None] = mapped_column(Integer)
    bearing_ball_mm: Mapped[float | None] = mapped_column(Float)
    bearing_pitch_mm: Mapped[float | None] = mapped_column(Float)
    bearing_contact_deg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    baseline: Mapped[dict | None] = mapped_column(JSON)
    baseline_built_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    readings: Mapped[list["Reading"]] = relationship(
        back_populates="asset", cascade="all, delete-orphan"
    )


class Reading(Base):
    __tablename__ = "readings"
    __table_args__ = (Index("ix_readings_asset_ts", "asset_id", "ts"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id", ondelete="CASCADE"))
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    sample_rate_hz: Mapped[float] = mapped_column(Float, nullable=False)
    sample_count: Mapped[int] = mapped_column(Integer, nullable=False)
    shaft_hz: Mapped[float] = mapped_column(Float, nullable=False)
    features: Mapped[dict] = mapped_column(JSON, nullable=False)
    velocity_rms_mm_s: Mapped[float] = mapped_column(Float, nullable=False)
    zone: Mapped[str] = mapped_column(String(1), nullable=False)
    anomaly_score: Mapped[float | None] = mapped_column(Float)
    health_index: Mapped[int] = mapped_column(Integer, nullable=False)

    asset: Mapped[Asset] = relationship(back_populates="readings")
    findings: Mapped[list["Finding"]] = relationship(
        back_populates="reading", cascade="all, delete-orphan"
    )


class Finding(Base):
    __tablename__ = "findings"
    __table_args__ = (Index("ix_findings_asset_ack", "asset_id", "acknowledged"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id", ondelete="CASCADE"))
    reading_id: Mapped[int] = mapped_column(ForeignKey("readings.id", ondelete="CASCADE"))
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    message: Mapped[str] = mapped_column(String(255), nullable=False)
    acknowledged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Set once enough readings in a row no longer show the finding.
    cleared_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    reading: Mapped[Reading] = relationship(back_populates="findings")
