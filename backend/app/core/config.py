from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "PortSafe API"
    api_prefix: str = "/api/v1"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    repository_mode: Literal["mock", "database"] = "mock"
    database_url: SecretStr | None = None
    simulation_interval_seconds: float = Field(default=5.0, gt=0, le=60)
    simulation_auto_start: bool = True
    official_data_enabled: bool = True
    official_data_cache_seconds: int = Field(default=300, ge=30, le=3600)
    official_data_timeout_seconds: float = Field(default=8.0, gt=0, le=30)
    aishub_api_key: SecretStr | None = None
    aishub_enabled: bool = False
    current_traffic_cache_seconds: int = Field(default=60, ge=60, le=3600)

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
