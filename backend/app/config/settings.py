from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    database_url: str = "sqlite:///./data/airpulse.db"
    jwt_secret: str = "development-only-change-me"
    aqi_api_key: str = ""
    weather_api_key: str = ""
    cors_origins: str = "http://localhost:5173"
    data_mode: str = "auto"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def origins(self): return [x.strip() for x in self.cors_origins.split(",")]

@lru_cache
def get_settings(): return Settings()
