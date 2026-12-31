from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from condition_monitor.config import get_settings
from condition_monitor.db.models import Asset, Finding, Reading
from condition_monitor.db.session import get_db
from condition_monitor.schemas import (
    AssetBase,
    AssetCreate,
    AssetOut,
    BaselineRequest,
    BearingFrequenciesOut,
    FindingOut,
    HealthOut,
    ReadingIn,
    ReadingOut,
    ShaftSpeed,
    TrendOut,
)
from condition_monitor.services.analysis import AnalysisService, bearing_for, limits_for
from condition_monitor.services.signal import SignalError

router = APIRouter(prefix="/api/v1/assets", tags=["assets"])


def _asset(db: Session, asset_id: int, lock: bool = False) -> Asset:
    asset = db.get(Asset, asset_id, with_for_update=lock)
    if asset is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "asset not found")
    return asset


@router.get("", response_model=list[AssetOut])
def list_assets(db: Session = Depends(get_db)):
    return db.scalars(select(Asset).order_by(Asset.id)).all()


@router.post("", response_model=AssetOut, status_code=status.HTTP_201_CREATED)
def create_asset(body: AssetCreate, db: Session = Depends(get_db)):
    asset = Asset(**body.model_dump())
    db.add(asset)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "asset name already exists") from None
    db.refresh(asset)
    return asset


@router.get("/{asset_id}", response_model=AssetOut)
def get_asset(asset_id: int, db: Session = Depends(get_db)):
    return _asset(db, asset_id)


@router.put("/{asset_id}", response_model=AssetOut)
def update_asset(asset_id: int, body: AssetBase, db: Session = Depends(get_db)):
    asset = _asset(db, asset_id)
    for key, value in body.model_dump().items():
        setattr(asset, key, value)
    db.commit()
    db.refresh(asset)
    return asset


@router.delete("/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_asset(asset_id: int, db: Session = Depends(get_db)):
    db.delete(_asset(db, asset_id))
    db.commit()


@router.get("/{asset_id}/bearing-frequencies", response_model=BearingFrequenciesOut)
def bearing_frequencies(
    asset_id: int, shaft_hz: ShaftSpeed | None = None, db: Session = Depends(get_db)
):
    asset = _asset(db, asset_id)
    speed = shaft_hz or asset.shaft_hz
    bf = bearing_for(asset, speed)
    if bf is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "asset has no bearing geometry")
    return BearingFrequenciesOut(shaft_hz=speed, bpfo=bf.bpfo, bpfi=bf.bpfi, bsf=bf.bsf, ftf=bf.ftf)


@router.post("/{asset_id}/readings", response_model=ReadingOut, status_code=status.HTTP_201_CREATED)
def add_reading(asset_id: int, body: ReadingIn, db: Session = Depends(get_db)):
    # One reading of an asset at a time, so that a reading sent twice is stored once.
    asset = _asset(db, asset_id, lock=True)
    try:
        reading = AnalysisService(db, get_settings()).analyze(
            asset, body.samples, body.sample_rate_hz, body.shaft_hz, body.ts
        )
    except (SignalError, ValueError) as exc:
        db.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from None
    return reading


@router.get("/{asset_id}/readings", response_model=list[ReadingOut])
def list_readings(
    asset_id: int, limit: int = Query(default=100, ge=1, le=5000), db: Session = Depends(get_db)
):
    _asset(db, asset_id)
    return db.scalars(
        select(Reading)
        .where(Reading.asset_id == asset_id)
        .options(selectinload(Reading.findings))
        .order_by(Reading.ts.desc())
        .limit(limit)
    ).all()


@router.post("/{asset_id}/baseline", response_model=AssetOut)
def rebuild_baseline(asset_id: int, body: BaselineRequest, db: Session = Depends(get_db)):
    asset = _asset(db, asset_id)
    try:
        AnalysisService(db, get_settings()).rebuild_baseline(asset, body.last_n, body.accept_faults)
    except ValueError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from None
    db.refresh(asset)
    return asset


@router.get("/{asset_id}/health", response_model=HealthOut)
def health(asset_id: int, db: Session = Depends(get_db)):
    asset = _asset(db, asset_id)
    ab, bc, cd = limits_for(asset)
    latest = db.scalar(
        select(Reading)
        .where(Reading.asset_id == asset_id)
        .order_by(Reading.ts.desc(), Reading.id.desc())
        .limit(1)
    )
    open_findings = db.scalars(
        select(Finding)
        .where(
            Finding.asset_id == asset_id,
            Finding.acknowledged.is_(False),
            Finding.cleared_at.is_(None),
        )
        .order_by(Finding.ts.desc())
        .limit(50)
    ).all()
    service = AnalysisService(db, get_settings())
    result = service.trend(asset)
    trend = (
        None
        if result is None
        else TrendOut(
            slope_mm_s_per_day=round(result.slope_per_day, 6),
            days_to_zone_d=None if result.days_to_limit is None else round(result.days_to_limit, 2),
            points=result.points,
        )
    )
    note = service.silence_note(latest) if latest else "no reading yet"
    status_: Literal["no_data", "ok", "watch", "alarm"]
    if latest is None:
        status_ = "no_data"
    elif latest.zone == "D" or any(f.severity == "critical" for f in open_findings):
        status_ = "alarm"
    elif latest.zone == "C" or open_findings:
        status_ = "watch"
    elif note:
        status_ = "no_data"
    else:
        status_ = "ok"
    # A fault that was seen last stays visible. A good value that no longer holds does not.
    shown = latest if latest and (note is None or latest.zone in "CD") else None
    return HealthOut(
        asset_id=asset.id,
        asset=asset.name,
        status=status_,
        status_note=note,
        last_reading_at=latest.ts if latest else None,
        zone=shown.zone if shown else None,
        health_index=shown.health_index if shown else None,
        velocity_rms_mm_s=latest.velocity_rms_mm_s if latest else None,
        anomaly_score=shown.anomaly_score if shown else None,
        baseline_ready=asset.baseline is not None,
        baseline_note=None if asset.baseline else service.baseline_note(asset),
        open_findings=[FindingOut.model_validate(f) for f in open_findings],
        trend=trend,
        zone_limits_mm_s={"A/B": ab, "B/C": bc, "C/D": cd},
    )
