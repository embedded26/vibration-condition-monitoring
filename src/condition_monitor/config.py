"""Application settings loaded from environment variables."""

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    app_env: str = "development"
    log_level: str = "INFO"
    # Required. There is no usable default, so the service cannot start with a known key.
    api_key: str = Field(default="", validate_default=True)
    database_url: str = "sqlite:///./dev.db"

    baseline_samples: int = Field(default=10, ge=3, le=500)
    # A reading below this is taken as a stopped machine or a dead sensor. It never becomes part of
    # a baseline or a trend and clears no finding.
    baseline_min_velocity_mm_s: float = Field(default=0.05, ge=0)
    anomaly_z_threshold: float = Field(default=3.0, gt=0)
    # Consecutive readings without a finding before it clears.
    finding_clear_readings: int = Field(default=3, ge=1, le=100)
    # Without a newer reading than this the health is unknown. 0 switches the check off.
    reading_max_age_days: float = Field(default=35, ge=0, le=36_500)
    max_window_samples: int = Field(default=65_536, ge=256)
    trend_window: int = Field(default=30, ge=3)

    @field_validator("api_key")
    @classmethod
    def reject_missing_or_placeholder_key(cls, v: str) -> str:
        if len(v) < 8 or v == "dev-insecure-key" or v.startswith("change-me"):
            raise ValueError(
                "set API_KEY to a long random value, for example from: openssl rand -hex 32"
            )
        return v


@lru_cache
def get_settings() -> Settings:
    return Settings()
