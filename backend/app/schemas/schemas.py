from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: Optional[Dict[str, Any]] = None


class LocationResponse(BaseModel):
    id: Optional[int] = None
    name: str
    state: Optional[str] = None
    country: str
    country_code: Optional[str] = None
    latitude: float
    longitude: float
    timezone: Optional[str] = None


class PollutantDetail(BaseModel):
    code: str
    label: str
    full_name: str
    concentration: Optional[float] = None
    unit: str
    averaging_period: str
    sub_index: Optional[int] = None
    available: bool


class WeatherSnapshot(BaseModel):
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    pressure: Optional[float] = None
    wind_speed: Optional[float] = None
    wind_direction: Optional[float] = None


class HealthRecommendationResponse(BaseModel):
    aqi: Optional[int] = None
    category: str
    color: str
    health_impact: str
    summary: str
    actions: List[str]
    groups: Dict[str, str]
    disclaimer: str


class CurrentAQIResponse(BaseModel):
    location: LocationResponse
    aqi: Optional[int] = None
    category: str
    color: str
    health_impact: str
    is_valid_aqi: bool
    validity_reason: Optional[str] = None
    dominant_pollutant: Optional[str] = None
    dominant_pollutant_label: Optional[str] = None
    valid_pollutant_count: int
    standard: str
    data_kind: str = "calculated_from_observed"
    source: str
    observed_at: datetime
    fetched_at: datetime
    is_cached: bool = False
    is_stale: bool = False
    warnings: List[str] = Field(default_factory=list)
    pollutants: List[PollutantDetail]
    weather: WeatherSnapshot
    recommendations: HealthRecommendationResponse


class HistoryPoint(BaseModel):
    observed_at: datetime
    aqi: Optional[int] = None
    category: str
    color: str
    dominant_pollutant: Optional[str] = None
    pm25: Optional[float] = None
    pm10: Optional[float] = None
    no2: Optional[float] = None
    so2: Optional[float] = None
    co: Optional[float] = None
    o3: Optional[float] = None
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    wind_speed: Optional[float] = None
    source: str
    data_kind: str = "observed"


class HistoryResponse(BaseModel):
    location: LocationResponse
    range_label: str
    source: str
    standard: str
    available_count: int
    summary: Dict[str, Any]
    points: List[HistoryPoint]


class ForecastPoint(BaseModel):
    horizon_hours: int
    predicted_for: datetime
    predicted_aqi: int
    category: str
    color: str
    lower_bound: Optional[int] = None
    upper_bound: Optional[int] = None
    data_kind: str = "ml_forecast"


class ModelMeta(BaseModel):
    model_name: str
    algorithm: Optional[str] = None
    model_version: str
    is_trained: bool
    mae: Optional[float] = None
    rmse: Optional[float] = None
    r2: Optional[float] = None
    training_records: int = 0
    dataset_source: Optional[str] = None
    trained_at: Optional[str] = None
    evaluation_method: Optional[str] = None
    limitation_note: Optional[str] = None
    horizon_metrics: Optional[Dict[str, Any]] = None
    candidates_comparison: Optional[List[Dict[str, Any]]] = None


class ForecastResponse(BaseModel):
    location: LocationResponse
    observed_aqi: Optional[int] = None
    observed_category: str
    observed_at: datetime
    standard: str
    model: ModelMeta
    forecasts: List[ForecastPoint]
    trend: str
    generated_at: datetime


class PredictionGenerateRequest(BaseModel):
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    name: Optional[str] = Field(default=None, max_length=150)
    horizons: List[int] = Field(default=[1, 6, 12, 24, 48])


class CityCompareRequest(BaseModel):
    locations: List[Dict[str, Any]] = Field(min_length=1, max_length=4)


class FavoriteRequest(BaseModel):
    location_id: int


class PreferenceUpdateRequest(BaseModel):
    default_location_id: Optional[int] = None
    theme: Optional[str] = Field(default=None, pattern="^(light|dark)$")
    refresh_interval_seconds: Optional[int] = Field(default=None, ge=60, le=3600)
    alert_threshold_aqi: Optional[int] = Field(default=None, ge=50, le=500)
    temperature_unit: Optional[str] = Field(default=None, pattern="^(C|F)$")

    model_config = ConfigDict(extra="ignore")
