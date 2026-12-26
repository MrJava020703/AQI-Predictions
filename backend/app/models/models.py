from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from app.database.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    preferences = relationship("UserPreference", back_populates="user", uselist=False, cascade="all, delete-orphan")
    favorites = relationship("FavoriteCity", back_populates="user", cascade="all, delete-orphan")


class UserPreference(Base):
    __tablename__ = "user_preferences"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    default_location_id = Column(Integer, ForeignKey("locations.id", ondelete="SET NULL"), nullable=True)
    theme = Column(String(20), default="light", nullable=False)
    refresh_interval_seconds = Column(Integer, default=300, nullable=False)
    alert_threshold_aqi = Column(Integer, default=200, nullable=False)
    temperature_unit = Column(String(5), default="C", nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="preferences")


class Location(Base):
    __tablename__ = "locations"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), index=True, nullable=False)
    state = Column(String(150), nullable=True)
    country = Column(String(100), nullable=False, default="India")
    country_code = Column(String(10), nullable=True)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    timezone = Column(String(80), nullable=True)
    is_default = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("latitude", "longitude", name="uq_location_coords"),
        Index("idx_location_name_country", "name", "country"),
    )

    aqi_readings = relationship("AQIReading", back_populates="location", cascade="all, delete-orphan")
    predictions = relationship("AQIPrediction", back_populates="location", cascade="all, delete-orphan")


class AQIReading(Base):
    __tablename__ = "aqi_readings"

    id = Column(Integer, primary_key=True, index=True)
    location_id = Column(Integer, ForeignKey("locations.id", ondelete="CASCADE"), nullable=False, index=True)
    aqi = Column(Integer, nullable=True)  # Nullable when insufficient pollutants for valid CPCB AQI
    category = Column(String(40), nullable=True)
    dominant_pollutant = Column(String(20), nullable=True)
    standard = Column(String(40), default="CPCB India National AQI", nullable=False)
    is_valid_aqi = Column(Boolean, default=False, nullable=False)
    source = Column(String(100), nullable=False)
    data_kind = Column(String(20), default="observed", nullable=False)  # observed | calculated
    temperature = Column(Float, nullable=True)
    humidity = Column(Float, nullable=True)
    pressure = Column(Float, nullable=True)
    wind_speed = Column(Float, nullable=True)
    wind_direction = Column(Float, nullable=True)
    observed_at = Column(DateTime(timezone=True), nullable=False, index=True)
    fetched_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("location_id", "observed_at", "source", name="uq_aqi_reading_obs"),
        Index("idx_aqi_readings_loc_time", "location_id", "observed_at"),
    )

    location = relationship("Location", back_populates="aqi_readings")
    pollutants = relationship("PollutantReading", back_populates="reading", cascade="all, delete-orphan")


class PollutantReading(Base):
    __tablename__ = "pollutant_readings"

    id = Column(Integer, primary_key=True, index=True)
    aqi_reading_id = Column(Integer, ForeignKey("aqi_readings.id", ondelete="CASCADE"), nullable=False, index=True)
    pollutant_code = Column(String(20), nullable=False)  # pm25, pm10, no2, so2, co, o3, nh3, pb
    concentration = Column(Float, nullable=True)
    unit = Column(String(20), nullable=False)  # ug/m3 or mg/m3
    sub_index = Column(Integer, nullable=True)
    averaging_period = Column(String(20), nullable=False)  # 24-hr or 8-hr

    __table_args__ = (
        UniqueConstraint("aqi_reading_id", "pollutant_code", name="uq_pollutant_per_reading"),
    )

    reading = relationship("AQIReading", back_populates="pollutants")


class PredictionModel(Base):
    __tablename__ = "prediction_models"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    version = Column(String(40), nullable=False, index=True)
    algorithm = Column(String(80), nullable=False)
    horizon_hours = Column(Integer, nullable=True)
    mae = Column(Float, nullable=True)
    rmse = Column(Float, nullable=True)
    r2 = Column(Float, nullable=True)
    training_records = Column(Integer, default=0, nullable=False)
    dataset_source = Column(String(150), nullable=True)
    feature_names = Column(JSON, nullable=True)
    metrics_json = Column(JSON, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    trained_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("name", "version", "horizon_hours", name="uq_model_version_horizon"),
    )


class AQIPrediction(Base):
    __tablename__ = "aqi_predictions"

    id = Column(Integer, primary_key=True, index=True)
    location_id = Column(Integer, ForeignKey("locations.id", ondelete="CASCADE"), nullable=False, index=True)
    model_id = Column(Integer, ForeignKey("prediction_models.id", ondelete="SET NULL"), nullable=True)
    model_version = Column(String(40), nullable=False)
    horizon_hours = Column(Integer, nullable=False)
    predicted_aqi = Column(Integer, nullable=False)
    predicted_category = Column(String(40), nullable=False)
    lower_bound = Column(Integer, nullable=True)  # Calibrated residual-based uncertainty interval
    upper_bound = Column(Integer, nullable=True)
    predicted_for = Column(DateTime(timezone=True), nullable=False, index=True)
    based_on_time = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (
        Index("idx_predictions_loc_for", "location_id", "predicted_for"),
    )

    location = relationship("Location", back_populates="predictions")


class HistoricalAnalytic(Base):
    __tablename__ = "historical_analytics"

    id = Column(Integer, primary_key=True, index=True)
    location_id = Column(Integer, ForeignKey("locations.id", ondelete="CASCADE"), nullable=False, index=True)
    period_type = Column(String(20), nullable=False)  # 24h | 7d | 30d | monthly
    period_label = Column(String(40), nullable=False)
    avg_aqi = Column(Float, nullable=True)
    min_aqi = Column(Integer, nullable=True)
    max_aqi = Column(Integer, nullable=True)
    avg_pm25 = Column(Float, nullable=True)
    avg_pm10 = Column(Float, nullable=True)
    dominant_pollutant = Column(String(20), nullable=True)
    sample_count = Column(Integer, default=0, nullable=False)
    computed_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("location_id", "period_type", "period_label", name="uq_hist_analytic_period"),
    )


class APILog(Base):
    __tablename__ = "api_logs"

    id = Column(Integer, primary_key=True, index=True)
    provider = Column(String(60), nullable=False, index=True)
    endpoint = Column(String(255), nullable=False)
    status_code = Column(Integer, nullable=True)
    duration_ms = Column(Float, nullable=True)
    success = Column(Boolean, default=True, nullable=False)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


class FavoriteCity(Base):
    __tablename__ = "favorite_cities"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    location_id = Column(Integer, ForeignKey("locations.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (UniqueConstraint("user_id", "location_id", name="uq_user_fav_location"),)
    user = relationship("User", back_populates="favorites")


class Alert(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, index=True)
    location_id = Column(Integer, ForeignKey("locations.id", ondelete="CASCADE"), nullable=False)
    threshold_aqi = Column(Integer, default=200, nullable=False)
    observed_aqi = Column(Integer, nullable=False)
    message = Column(String(300), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
