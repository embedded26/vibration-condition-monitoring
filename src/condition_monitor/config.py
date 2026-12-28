"""Application settings loaded from environment variables."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    log_level: str = "INFO"
    api_key: str = Field(default="dev-insecure-key", min_length=8)
    database_url: str = "sqlite:///./dev.db"

    baseline_samples: int = Field(default=10, ge=3, le=500)
    anomaly_z_threshold: float = Field(default=3.0, gt=0)
    # Consecutive readings without a finding before it clears.
    finding_clear_readings: int = Field(default=3, ge=1, le=100)
    max_window_samples: int = Field(default=65_536, ge=256)
    trend_window: int = Field(default=30, ge=3)


@lru_cache
def get_settings() -> Settings:
    return Settings()
