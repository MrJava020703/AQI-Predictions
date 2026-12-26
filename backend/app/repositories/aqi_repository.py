from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import desc
from sqlalchemy.orm import Session
from app.models.models import (
    AQIReading,
    AQIPrediction,
    Alert,
    HistoricalAnalytic,
    Location,
    PollutantReading,
    PredictionModel,
)
from app.services.aqi_calculator import POLLUTANT_META, STANDARD_NAME


def get_or_create_location(
    db: Session,
    name: str,
    country: str,
    latitude: float,
    longitude: float,
    state: Optional[str] = None,
    country_code: Optional[str] = None,
    tz_name: Optional[str] = None,
    is_default: bool = False,
) -> Location:
    lat_r = round(float(latitude), 4)
    lon_r = round(float(longitude), 4)
    loc = db.query(Location).filter(Location.latitude == lat_r, Location.longitude == lon_r).first()
    if loc:
        if not loc.state and state:
            loc.state = state
            db.commit()
            db.refresh(loc)
        return loc

    loc = Location(
        name=name,
        state=state,
        country=country,
        country_code=country_code,
        latitude=lat_r,
        longitude=lon_r,
        timezone=tz_name,
        is_default=is_default,
    )
    db.add(loc)
    db.commit()
    db.refresh(loc)
    return loc


def save_aqi_reading(
    db: Session,
    location: Location,
    observed_at: datetime,
    source: str,
    aqi_result: Any,
    concentrations: Dict[str, Optional[float]],
    weather: Dict[str, Optional[float]],
    data_kind: str = "observed",
) -> AQIReading:
    obs_utc = observed_at.astimezone(timezone.utc) if observed_at.tzinfo else observed_at.replace(tzinfo=timezone.utc)
    # Deduplicate by (location_id, observed_at, source)
    existing = (
        db.query(AQIReading)
        .filter(
            AQIReading.location_id == location.id,
            AQIReading.observed_at == obs_utc,
            AQIReading.source == source,
        )
        .first()
    )
    if existing:
        return existing

    reading = AQIReading(
        location_id=location.id,
        aqi=aqi_result.aqi,
        category=aqi_result.category,
        dominant_pollutant=aqi_result.dominant_pollutant,
        standard=STANDARD_NAME,
        is_valid_aqi=aqi_result.is_valid,
        source=source,
        data_kind=data_kind,
        temperature=weather.get("temperature"),
        humidity=weather.get("humidity"),
        pressure=weather.get("pressure"),
        wind_speed=weather.get("wind_speed"),
        wind_direction=weather.get("wind_direction"),
        observed_at=obs_utc,
    )
    db.add(reading)
    db.flush()

    for code, conc in concentrations.items():
        if code not in POLLUTANT_META:
            continue
        meta = POLLUTANT_META[code]
        db.add(
            PollutantReading(
                aqi_reading_id=reading.id,
                pollutant_code=code,
                concentration=conc,
                unit=meta["unit"],
                sub_index=aqi_result.sub_indices.get(code),
                averaging_period=meta["averaging_period"],
            )
        )

    # Create alert record if Severe / Very Poor threshold crossed
    if aqi_result.is_valid and aqi_result.aqi is not None and aqi_result.aqi >= 301:
        recent_alert = (
            db.query(Alert)
            .filter(Alert.location_id == location.id)
            .order_by(desc(Alert.created_at))
            .first()
        )
        should_create = True
        if recent_alert and recent_alert.created_at:
            rc = recent_alert.created_at
            rc_utc = rc.astimezone(timezone.utc) if rc.tzinfo else rc.replace(tzinfo=timezone.utc)
            if (datetime.now(timezone.utc) - rc_utc).total_seconds() < 3600:
                should_create = False
        if should_create:
            db.add(
                Alert(
                    location_id=location.id,
                    threshold_aqi=301,
                    observed_aqi=aqi_result.aqi,
                    message=f"{location.name}: {aqi_result.category} air quality (CPCB AQI {aqi_result.aqi}, dominant {aqi_result.dominant_pollutant_label}).",
                )
            )

    db.commit()
    db.refresh(reading)
    return reading


def get_latest_reading(db: Session, location_id: int) -> Optional[AQIReading]:
    return (
        db.query(AQIReading)
        .filter(AQIReading.location_id == location_id)
        .order_by(desc(AQIReading.observed_at))
        .first()
    )


def save_predictions(
    db: Session,
    location_id: int,
    model_version: str,
    based_on_time: datetime,
    forecast_points: List[Dict[str, Any]],
) -> None:
    model_row = (
        db.query(PredictionModel)
        .filter(PredictionModel.version == model_version, PredictionModel.is_active == True)
        .first()
    )
    for pt in forecast_points:
        db.add(
            AQIPrediction(
                location_id=location_id,
                model_id=model_row.id if model_row else None,
                model_version=model_version,
                horizon_hours=pt["horizon_hours"],
                predicted_aqi=pt["predicted_aqi"],
                predicted_category=pt["category"],
                lower_bound=pt.get("lower_bound"),
                upper_bound=pt.get("upper_bound"),
                predicted_for=pt["predicted_for"],
                based_on_time=based_on_time,
            )
        )
    db.commit()


def upsert_historical_analytic(
    db: Session,
    location_id: int,
    period_type: str,
    period_label: str,
    stats: Dict[str, Any],
) -> None:
    existing = (
        db.query(HistoricalAnalytic)
        .filter(
            HistoricalAnalytic.location_id == location_id,
            HistoricalAnalytic.period_type == period_type,
            HistoricalAnalytic.period_label == period_label,
        )
        .first()
    )
    if existing:
        existing.avg_aqi = stats.get("avg_aqi")
        existing.min_aqi = stats.get("min_aqi")
        existing.max_aqi = stats.get("max_aqi")
        existing.avg_pm25 = stats.get("avg_pm25")
        existing.avg_pm10 = stats.get("avg_pm10")
        existing.dominant_pollutant = stats.get("dominant_pollutant")
        existing.sample_count = stats.get("sample_count", 0)
        existing.computed_at = datetime.now(timezone.utc)
    else:
        db.add(
            HistoricalAnalytic(
                location_id=location_id,
                period_type=period_type,
                period_label=period_label,
                avg_aqi=stats.get("avg_aqi"),
                min_aqi=stats.get("min_aqi"),
                max_aqi=stats.get("max_aqi"),
                avg_pm25=stats.get("avg_pm25"),
                avg_pm10=stats.get("avg_pm10"),
                dominant_pollutant=stats.get("dominant_pollutant"),
                sample_count=stats.get("sample_count", 0),
            )
        )
    db.commit()
