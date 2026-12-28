"""Application service: turns a raw waveform into a stored, diagnosed reading."""

from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from condition_monitor.config import Settings
from condition_monitor.db.models import Asset, Finding, Reading
from condition_monitor.services import iso10816
from condition_monitor.services.baseline import (
    Baseline,
    anomaly_score,
    build_baseline,
    health_index,
)
from condition_monitor.services.diagnostics import diagnose
from condition_monitor.services.signal import (
    BearingGeometry,
    bearing_frequencies,
    extract_features,
)
from condition_monitor.services.trend import TrendResult, linear_trend


def bearing_for(asset: Asset, shaft_hz: float):
    if asset.bearing_elements and asset.bearing_ball_mm and asset.bearing_pitch_mm:
        geom = BearingGeometry(
            asset.bearing_elements,
            asset.bearing_ball_mm,
            asset.bearing_pitch_mm,
            asset.bearing_contact_deg,
        )
        return bearing_frequencies(geom, shaft_hz)
    return None


def _baseline(asset: Asset) -> Baseline | None:
    if not asset.baseline:
        return None
    return Baseline(asset.baseline["mean"], asset.baseline["std"], asset.baseline["samples"])


class AnalysisService:
    def __init__(self, db: Session, settings: Settings) -> None:
        self.db = db
        self.settings = settings

    def analyze(
        self,
        asset: Asset,
        samples: list[float],
        sample_rate_hz: float,
        shaft_hz: float | None = None,
        ts: datetime | None = None,
    ) -> Reading:
        if len(samples) > self.settings.max_window_samples:
            raise ValueError(f"window exceeds {self.settings.max_window_samples} samples")
        speed = shaft_hz or asset.shaft_hz
        features = extract_features(samples, sample_rate_hz, speed, bearing_for(asset, speed))
        fdict = features.as_dict()
        zone, findings = diagnose(features, asset.machine_group, asset.foundation)

        baseline = _baseline(asset)
        score = anomaly_score(fdict, baseline) if baseline else None
        if score is not None and score >= self.settings.anomaly_z_threshold:
            findings.append(_anomaly_finding(score))

        reading = Reading(
            asset_id=asset.id,
            ts=ts or datetime.now(UTC),
            sample_rate_hz=sample_rate_hz,
            sample_count=len(samples),
            shaft_hz=speed,
            features=fdict,
            velocity_rms_mm_s=fdict["velocity_rms_mm_s"],
            zone=zone,
            anomaly_score=None if score is None else round(score, 3),
            health_index=health_index(zone, score, self.settings.anomaly_z_threshold),
        )
        self.db.add(reading)
        self.db.flush()
        for f in findings:
            self.db.add(
                Finding(
                    asset_id=asset.id,
                    reading_id=reading.id,
                    ts=reading.ts,
                    code=f.code,
                    severity=f.severity,
                    message=f.message,
                )
            )
        self.db.flush()
        self._clear_findings(asset)
        self.db.commit()

        if baseline is None:
            self._auto_baseline(asset)
        self.db.refresh(reading)
        return reading

    def _clear_findings(self, asset: Asset) -> None:
        """Clear findings that none of the latest readings show any more.

        Readings are taken by their own time, so one that arrives late counts where it belongs.
        """
        n = self.settings.finding_clear_readings
        recent = self.db.execute(
            select(Reading.id, Reading.ts)
            .where(Reading.asset_id == asset.id)
            .order_by(Reading.ts.desc(), Reading.id.desc())
            .limit(n)
        ).all()
        if len(recent) < n:
            return
        still_seen = self.db.scalars(
            select(Finding.code).where(Finding.reading_id.in_([r.id for r in recent])).distinct()
        ).all()
        self.db.execute(
            update(Finding)
            .where(
                Finding.asset_id == asset.id,
                Finding.cleared_at.is_(None),
                Finding.code.not_in(still_seen),
            )
            .values(cleared_at=recent[0].ts)
        )

    def _auto_baseline(self, asset: Asset) -> None:
        """Commissioning: the first N readings of a new asset become its baseline."""
        n = self.settings.baseline_samples
        rows = self.db.scalars(
            select(Reading.features)
            .where(Reading.asset_id == asset.id)
            .order_by(Reading.ts)
            .limit(n)
        ).all()
        if len(rows) >= n:
            self.set_baseline(asset, list(rows))

    def rebuild_baseline(self, asset: Asset, last_n: int) -> Baseline:
        rows = self.db.scalars(
            select(Reading.features)
            .where(Reading.asset_id == asset.id)
            .order_by(Reading.ts.desc())
            .limit(last_n)
        ).all()
        return self.set_baseline(asset, list(rows))

    def set_baseline(self, asset: Asset, rows: list[dict]) -> Baseline:
        b = build_baseline(rows)
        asset.baseline = {"mean": b.mean, "std": b.std, "samples": b.samples}
        asset.baseline_built_at = datetime.now(UTC)
        self.db.commit()
        return b

    def trend(self, asset: Asset) -> TrendResult | None:
        rows = self.db.execute(
            select(Reading.ts, Reading.velocity_rms_mm_s)
            .where(Reading.asset_id == asset.id)
            .order_by(Reading.ts.desc())
            .limit(self.settings.trend_window)
        ).all()
        points = [(ts, v) for ts, v in reversed(rows)]
        _, _, cd = iso10816.limits(asset.machine_group, asset.foundation)
        return linear_trend(points, cd)


def _anomaly_finding(score: float):
    from condition_monitor.services.diagnostics import Finding as F

    return F("ANOMALY", "warning", f"Features deviate from baseline (max z-score {score:.1f}).")
