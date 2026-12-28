from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from condition_monitor.db.models import Finding
from condition_monitor.db.session import get_db
from condition_monitor.schemas import FindingOut

router = APIRouter(prefix="/api/v1/findings", tags=["findings"])


@router.get("", response_model=list[FindingOut])
def list_findings(
    severity: Literal["info", "warning", "critical"] | None = None,
    acknowledged: bool | None = None,
    cleared: bool | None = None,
    asset_id: int | None = None,
    limit: int = Query(default=200, ge=1, le=5000),
    db: Session = Depends(get_db),
):
    q = select(Finding).order_by(Finding.ts.desc())
    if severity:
        q = q.where(Finding.severity == severity)
    if acknowledged is not None:
        q = q.where(Finding.acknowledged.is_(acknowledged))
    if cleared is not None:
        q = q.where(Finding.cleared_at.is_not(None) if cleared else Finding.cleared_at.is_(None))
    if asset_id is not None:
        q = q.where(Finding.asset_id == asset_id)
    return db.scalars(q.limit(limit)).all()


@router.post("/{finding_id}/ack", response_model=FindingOut)
def acknowledge(finding_id: int, db: Session = Depends(get_db)):
    finding = db.get(Finding, finding_id)
    if finding is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "finding not found")
    finding.acknowledged = True
    db.commit()
    db.refresh(finding)
    return finding
