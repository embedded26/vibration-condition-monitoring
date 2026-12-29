"""API request and response models."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Limit = Annotated[float, Field(gt=0, le=1000)]


class AssetBase(BaseModel):
    location: str = Field(default="", max_length=128)
    machine_group: Literal["group1", "group2"] = "group2"
    foundation: Literal["rigid", "flexible"] = "rigid"
    zone_limits_mm_s: tuple[Limit, Limit, Limit] | None = Field(
        default=None, description="A/B, B/C and C/D boundaries, instead of those of the class"
    )
    shaft_hz: float = Field(gt=0, le=1000, description="Nominal running speed in Hz")
    bearing_elements: int | None = Field(default=None, ge=3, le=100)
    bearing_ball_mm: float | None = Field(default=None, gt=0)
    bearing_pitch_mm: float | None = Field(default=None, gt=0)
    bearing_contact_deg: float = Field(default=0.0, ge=0, lt=90)

    @field_validator("zone_limits_mm_s")
    @classmethod
    def limits_ascend(cls, v: tuple[float, float, float] | None):
        if v is not None and not v[0] < v[1] < v[2]:
            raise ValueError("zone limits must ascend")
        return v

    @model_validator(mode="after")
    def bearing_complete(self):
        values = (self.bearing_elements, self.bearing_ball_mm, self.bearing_pitch_mm)
        if any(v is not None for v in values) and not all(v is not None for v in values):
            raise ValueError("bearing_elements, bearing_ball_mm and bearing_pitch_mm go together")
        if self.bearing_ball_mm and self.bearing_pitch_mm:
            if self.bearing_ball_mm >= self.bearing_pitch_mm:
                raise ValueError("ball diameter must be smaller than pitch diameter")
        return self


class AssetCreate(AssetBase):
    name: str = Field(min_length=1, max_length=64, pattern=r"^[a-zA-Z0-9_.-]+$")


class AssetOut(AssetCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    baseline_built_at: datetime | None


class ReadingIn(BaseModel):
    sample_rate_hz: float = Field(gt=0, le=200_000)
    samples: list[float] = Field(min_length=256)
    shaft_hz: float | None = Field(default=None, gt=0, le=1000)
    ts: datetime | None = None


class FindingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    asset_id: int
    reading_id: int
    ts: datetime
    code: str
    severity: str
    message: str
    acknowledged: bool
    cleared_at: datetime | None


class ReadingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    asset_id: int
    ts: datetime
    sample_rate_hz: float
    sample_count: int
    shaft_hz: float
    features: dict[str, float]
    velocity_rms_mm_s: float
    zone: str
    anomaly_score: float | None
    health_index: int
    findings: list[FindingOut] = []


class TrendOut(BaseModel):
    slope_mm_s_per_day: float
    days_to_zone_d: float | None
    points: int


class HealthOut(BaseModel):
    asset_id: int
    asset: str
    status: Literal["no_data", "ok", "watch", "alarm"]
    zone: str | None
    health_index: int | None
    velocity_rms_mm_s: float | None
    anomaly_score: float | None
    baseline_ready: bool
    baseline_note: str | None
    open_findings: list[FindingOut]
    trend: TrendOut | None
    zone_limits_mm_s: dict[str, float]


class BaselineRequest(BaseModel):
    last_n: int = Field(default=10, ge=2, le=1000)
    accept_faults: bool = Field(
        default=False, description="Also use readings that show a fault or a stopped machine"
    )


class BearingFrequenciesOut(BaseModel):
    shaft_hz: float
    bpfo: float
    bpfi: float
    bsf: float
    ftf: float
