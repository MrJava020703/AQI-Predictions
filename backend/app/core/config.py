from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "AeroSense AI API"
    app_version: str = "2.0.0"
    environment: str = "development"

    # Database: PostgreSQL recommended for production, SQLite supported locally
    database_url: str = "sqlite:///./data/aerosense.db"

    # Security
    jwt_secret: str = "dev-only-change-in-production-aerosense-secret-key"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440

    # External APIs (Open-Meteo requires no API key)
    openweather_api_key: str = ""
    aqi_api_key: str = ""  # Backward-compatible alias for OpenWeather API key
    open_meteo_aq_url: str = "https://air-quality-api.open-meteo.com/v1/air-quality"
    open_meteo_weather_url: str = "https://api.open-meteo.com/v1/forecast"
    open_meteo_geo_url: str = "https://geocoding-api.open-meteo.com/v1/search"
    openaq_api_key: str = ""
    data_mode: str = "live"  # live | auto | openweather

    # HTTP Client / Caching
    http_timeout_seconds: float = 10.0
    http_max_retries: int = 2
    cache_ttl_seconds: int = 300  # 5 minutes

    # Rate limiting
    rate_limit_default: str = "120/minute"

    # CORS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    # Logging
    log_level: str = "INFO"

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def origins(self) -> List[str]:
        return [x.strip() for x in self.cors_origins.split(",") if x.strip()]

    @property
    def effective_openweather_key(self) -> str:
        return self.openweather_api_key or self.aqi_api_key


@lru_cache
def get_settings() -> Settings:
    return Settings()
