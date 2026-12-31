"""API request and response models."""

from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Limit = Annotated[float, Field(gt=0, le=1000)]
ShaftSpeed = Annotated[float, Field(ge=0.01, le=1000)]
Millimetres = Annotated[float, Field(ge=0.001, le=100_000)]
CLOCK_TOLERANCE = timedelta(minutes=5)


class AssetBase(BaseModel):
    location: str = Field(default="", max_length=128)
    machine_group: Literal["group1", "group2"] = "group2"
    foundation: Literal["rigid", "flexible"] = "rigid"
    zone_limits_mm_s: tuple[Limit, Limit, Limit] | None = Field(
        default=None, description="A/B, B/C and C/D boundaries, instead of those of the class"
    )
    shaft_hz: ShaftSpeed = Field(description="Nominal running speed in Hz")
    bearing_elements: int | None = Field(default=None, ge=3, le=100)
    bearing_ball_mm: Millimetres | None = None
    bearing_pitch_mm: Millimetres | None = None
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


class AssetOut(BaseModel):
    """Without the limits for input, so that an asset stored by an older version can be read."""

    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    location: str
    machine_group: str
    foundation: str
    zone_limits_mm_s: tuple[float, float, float] | None
    shaft_hz: float
    bearing_elements: int | None
    bearing_ball_mm: float | None
    bearing_pitch_mm: float | None
    bearing_contact_deg: float
    baseline_built_at: datetime | None


class ReadingIn(BaseModel):
    sample_rate_hz: float = Field(ge=1, le=200_000)
    samples: list[float] = Field(min_length=256)
    shaft_hz: ShaftSpeed | None = None
    ts: datetime | None = None

    @field_validator("ts")
    @classmethod
    def not_in_the_future(cls, ts: datetime | None) -> datetime | None:
        """Such a reading would stay the latest one and hide the real condition until then."""
        if ts is None:
            return None
        try:
            ts = (ts if ts.tzinfo else ts.replace(tzinfo=UTC)).astimezone(UTC)
        except OverflowError:
            raise ValueError("ts is out of range") from None
        if ts > datetime.now(UTC) + CLOCK_TOLERANCE:
            raise ValueError("ts is in the future, check the clock")
        return ts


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
    status_note: str | None
    last_reading_at: datetime | None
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
