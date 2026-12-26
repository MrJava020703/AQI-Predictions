from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ExternalAPIError
from app.core.logging import logger
from app.core.security import create_access_token, get_current_user, hash_password, verify_password
from app.database.session import get_db
from app.ml.inference.predictor import forecast_service
from app.ml.preprocessing.features import HORIZONS
from app.models.models import (
    AQIReading,
    Alert,
    FavoriteCity,
    Location,
    PredictionModel,
    User,
    UserPreference,
)
from app.repositories.aqi_repository import (
    get_or_create_location,
    save_aqi_reading,
    save_predictions,
    upsert_historical_analytic,
)
from app.schemas.schemas import (
    CityCompareRequest,
    CurrentAQIResponse,
    FavoriteRequest,
    ForecastResponse,
    HistoryResponse,
    LoginRequest,
    PredictionGenerateRequest,
    PreferenceUpdateRequest,
    RegisterRequest,
    TokenResponse,
)
from app.services.aqi_calculator import STANDARD_NAME, get_category_info
from app.services.data_provider import DEFAULT_INDIAN_CITIES, data_provider
from app.services.health_recommendations import get_health_recommendations

router = APIRouter(prefix="/api/v1")


def _loc_dict(loc: Location) -> Dict[str, Any]:
    return {
        "id": loc.id,
        "name": loc.name,
        "state": loc.state,
        "country": loc.country,
        "country_code": loc.country_code,
        "latitude": loc.latitude,
        "longitude": loc.longitude,
        "timezone": loc.timezone,
    }


def _compute_summary(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    valid_aqis = [r["aqi"] for r in rows if r.get("aqi") is not None]
    pm25s = [r["pm25"] for r in rows if r.get("pm25") is not None]
    pm10s = [r["pm10"] for r in rows if r.get("pm10") is not None]
    doms = [r["dominant_pollutant"] for r in rows if r.get("dominant_pollutant")]
    dominant = max(set(doms), key=doms.count) if doms else None

    return {
        "sample_count": len(rows),
        "valid_aqi_count": len(valid_aqis),
        "avg_aqi": round(sum(valid_aqis) / len(valid_aqis), 1) if valid_aqis else None,
        "min_aqi": min(valid_aqis) if valid_aqis else None,
        "max_aqi": max(valid_aqis) if valid_aqis else None,
        "avg_pm25": round(sum(pm25s) / len(pm25s), 1) if pm25s else None,
        "avg_pm10": round(sum(pm10s) / len(pm10s), 1) if pm10s else None,
        "dominant_pollutant": dominant,
    }


async def _resolve_location(
    db: Session,
    latitude: float,
    longitude: float,
    name: Optional[str] = None,
    state: Optional[str] = None,
    country: Optional[str] = None,
) -> Location:
    if name:
        resolved_name, resolved_state, resolved_country = name, state, country or "Unknown"
    else:
        resolved_name, resolved_state, resolved_country = await data_provider.reverse_resolve_name(latitude, longitude)
    return get_or_create_location(
        db=db,
        name=resolved_name,
        state=resolved_state,
        country=resolved_country,
        latitude=latitude,
        longitude=longitude,
    )


async def _build_current_response(
    db: Session,
    latitude: float,
    longitude: float,
    name: Optional[str] = None,
    state: Optional[str] = None,
    country: Optional[str] = None,
) -> Dict[str, Any]:
    loc = await _resolve_location(db, latitude, longitude, name, state, country)
    raw = await data_provider.fetch_current(loc.latitude, loc.longitude, db=db)
    calc = raw["aqi_result"]

    save_aqi_reading(
        db=db,
        location=loc,
        observed_at=raw["observed_at"],
        source=raw["source"],
        aqi_result=calc,
        concentrations=raw["concentrations"],
        weather=raw["weather"],
    )

    return {
        "location": _loc_dict(loc),
        "aqi": calc.aqi,
        "category": calc.category,
        "color": calc.color,
        "health_impact": calc.health_impact,
        "is_valid_aqi": calc.is_valid,
        "validity_reason": calc.reason,
        "dominant_pollutant": calc.dominant_pollutant,
        "dominant_pollutant_label": calc.dominant_pollutant_label,
        "valid_pollutant_count": calc.valid_pollutant_count,
        "standard": STANDARD_NAME,
        "data_kind": "calculated_from_observed",
        "source": raw["source"],
        "observed_at": raw["observed_at"],
        "fetched_at": raw["fetched_at"],
        "is_cached": raw["is_cached"],
        "is_stale": raw["is_stale"],
        "warnings": calc.warnings,
        "pollutants": raw["pollutants"],
        "weather": raw["weather"],
        "recommendations": get_health_recommendations(calc.aqi),
    }


@router.get("/health", tags=["System"])
def health(db: Session = Depends(get_db)):
    settings = get_settings()
    model_meta = forecast_service.get_model_meta()
    db_ok = True
    try:
        db.execute(func.now())
    except Exception:
        db_ok = False
    return {
        "status": "healthy" if db_ok else "degraded",
        "service": settings.app_name,
        "version": settings.app_version,
        "database_connected": db_ok,
        "ml_model_trained": model_meta["is_trained"],
        "ml_model_version": model_meta["model_version"],
        "standard": STANDARD_NAME,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/locations/defaults", tags=["Locations"])
def get_default_locations(db: Session = Depends(get_db)):
    rows = db.query(Location).order_by(desc(Location.is_default), Location.name).limit(20).all()
    if rows:
        return [_loc_dict(r) for r in rows]
    return DEFAULT_INDIAN_CITIES


@router.get("/locations/search", tags=["Locations"])
async def search_locations(
    q: str = Query(..., min_length=1, max_length=100, description="City, state, or region name"),
    limit: int = Query(10, ge=1, le=20),
    db: Session = Depends(get_db),
):
    q_clean = q.strip()
    try:
        results = await data_provider.search_locations(q_clean, limit=limit, db=db)
        if results:
            return {"query": q_clean, "source": "Open-Meteo Geocoding API", "results": results}
    except ExternalAPIError as exc:
        logger.warning("Geocoding API failed, searching local reference locations: %s", exc.message)

    # Graceful fallback strictly to saved real geographic coordinates (no fake readings)
    local_matches = (
        db.query(Location)
        .filter((Location.name.ilike(f"%{q_clean}%")) | (Location.state.ilike(f"%{q_clean}%")))
        .limit(limit)
        .all()
    )
    return {
        "query": q_clean,
        "source": "Local city index (geocoding API unavailable)",
        "results": [_loc_dict(c) for c in local_matches],
    }


@router.get("/aqi/current", response_model=CurrentAQIResponse, tags=["Air Quality"])
async def get_current_aqi(
    latitude: float = Query(..., ge=-90.0, le=90.0),
    longitude: float = Query(..., ge=-180.0, le=180.0),
    name: Optional[str] = Query(None, max_length=150),
    state: Optional[str] = Query(None, max_length=150),
    country: Optional[str] = Query(None, max_length=100),
    db: Session = Depends(get_db),
):
    return await _build_current_response(db, latitude, longitude, name, state, country)


@router.get("/aqi/pollutants", tags=["Air Quality"])
async def get_pollutants(
    latitude: float = Query(..., ge=-90.0, le=90.0),
    longitude: float = Query(..., ge=-180.0, le=180.0),
    name: Optional[str] = Query(None, max_length=150),
    db: Session = Depends(get_db),
):
    res = await _build_current_response(db, latitude, longitude, name)
    return {
        "location": res["location"],
        "aqi": res["aqi"],
        "category": res["category"],
        "dominant_pollutant": res["dominant_pollutant"],
        "dominant_pollutant_label": res["dominant_pollutant_label"],
        "standard": res["standard"],
        "source": res["source"],
        "observed_at": res["observed_at"],
        "pollutants": res["pollutants"],
        "warnings": res["warnings"],
    }


@router.get("/aqi/history", response_model=HistoryResponse, tags=["Air Quality"])
async def get_aqi_history(
    latitude: float = Query(..., ge=-90.0, le=90.0),
    longitude: float = Query(..., ge=-180.0, le=180.0),
    days: int = Query(1, ge=1, le=90, description="History window in days (1, 7, 30, up to 90)"),
    name: Optional[str] = Query(None, max_length=150),
    db: Session = Depends(get_db),
):
    loc = await _resolve_location(db, latitude, longitude, name)
    rows = await data_provider.fetch_history_open_meteo(loc.latitude, loc.longitude, days=days, db=db)
    summary = _compute_summary(rows)
    label = f"{days * 24}h" if days == 1 else f"{days}d"

    upsert_historical_analytic(db, loc.id, label, datetime.now(timezone.utc).strftime("%Y-%m-%d"), summary)

    return {
        "location": _loc_dict(loc),
        "range_label": label,
        "source": rows[0]["source"] if rows else "Open-Meteo Air Quality API",
        "standard": STANDARD_NAME,
        "available_count": len(rows),
        "summary": summary,
        "points": rows,
    }


@router.get("/aqi/forecast", response_model=ForecastResponse, tags=["Predictions"])
async def get_aqi_forecast(
    latitude: float = Query(..., ge=-90.0, le=90.0),
    longitude: float = Query(..., ge=-180.0, le=180.0),
    horizon: int = Query(48, description="Max forecast horizon in hours (1, 6, 12, 24, 48)"),
    name: Optional[str] = Query(None, max_length=150),
    db: Session = Depends(get_db),
):
    if horizon not in HORIZONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Supported forecast horizons are {HORIZONS}.",
        )
    loc = await _resolve_location(db, latitude, longitude, name)
    # Fetch genuine past 4 days of hourly observations to populate all lag/rolling features
    history = await data_provider.fetch_history_open_meteo(loc.latitude, loc.longitude, days=4, db=db)
    if not history:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to retrieve recent observations required for ML forecasting.",
        )

    latest = history[-1]
    selected_horizons = [h for h in HORIZONS if h <= horizon]
    pred_result = forecast_service.predict(history, loc.latitude, loc.longitude, horizons=selected_horizons)

    if pred_result["is_trained"] and pred_result["forecasts"]:
        save_predictions(
            db=db,
            location_id=loc.id,
            model_version=pred_result["model"]["model_version"],
            based_on_time=latest["observed_at"],
            forecast_points=pred_result["forecasts"],
        )

    return {
        "location": _loc_dict(loc),
        "observed_aqi": latest["aqi"],
        "observed_category": latest["category"],
        "observed_at": latest["observed_at"],
        "standard": STANDARD_NAME,
        "model": pred_result["model"],
        "forecasts": pred_result["forecasts"],
        "trend": pred_result["trend"],
        "generated_at": datetime.now(timezone.utc),
    }


@router.post("/predictions/generate", response_model=ForecastResponse, tags=["Predictions"])
async def generate_prediction(
    payload: PredictionGenerateRequest,
    db: Session = Depends(get_db),
):
    invalid_h = [h for h in payload.horizons if h not in HORIZONS]
    if invalid_h:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported horizon(s): {invalid_h}. Supported: {HORIZONS}.",
        )
    loc = await _resolve_location(db, payload.latitude, payload.longitude, payload.name)
    history = await data_provider.fetch_history_open_meteo(loc.latitude, loc.longitude, days=4, db=db)
    if not history:
        raise HTTPException(status_code=503, detail="Insufficient recent observations for prediction.")

    latest = history[-1]
    pred_result = forecast_service.predict(history, loc.latitude, loc.longitude, horizons=payload.horizons)

    if pred_result["is_trained"] and pred_result["forecasts"]:
        save_predictions(
            db=db,
            location_id=loc.id,
            model_version=pred_result["model"]["model_version"],
            based_on_time=latest["observed_at"],
            forecast_points=pred_result["forecasts"],
        )

    return {
        "location": _loc_dict(loc),
        "observed_aqi": latest["aqi"],
        "observed_category": latest["category"],
        "observed_at": latest["observed_at"],
        "standard": STANDARD_NAME,
        "model": pred_result["model"],
        "forecasts": pred_result["forecasts"],
        "trend": pred_result["trend"],
        "generated_at": datetime.now(timezone.utc),
    }


@router.get("/cities/compare", tags=["Comparison"])
async def compare_cities_get(
    cities: str = Query(
        default="New Delhi,Mumbai,Bengaluru,Kolkata",
        description="Comma-separated list of up to 4 city names",
    ),
    db: Session = Depends(get_db),
):
    names = [n.strip() for n in cities.split(",") if n.strip()][:4]
    if not names:
        raise HTTPException(status_code=400, detail="Provide at least one city name.")

    async def _fetch_one(city_name: str):
        matches = db.query(Location).filter(Location.name.ilike(f"%{city_name}%")).first()
        if matches:
            lat, lon, resolved_name, state, country = matches.latitude, matches.longitude, matches.name, matches.state, matches.country
        else:
            found = await data_provider.search_locations(city_name, limit=1, db=db)
            if not found:
                return {"error": f"City '{city_name}' not found", "name": city_name}
            f = found[0]
            lat, lon, resolved_name, state, country = f["latitude"], f["longitude"], f["name"], f.get("state"), f["country"]

        curr = await _build_current_response(db, lat, lon, resolved_name, state, country)
        hist = await data_provider.fetch_history_open_meteo(lat, lon, days=1, db=db)
        return {
            **curr,
            "trend_24h": [
                {"observed_at": h["observed_at"], "aqi": h["aqi"], "pm25": h["pm25"], "pm10": h["pm10"]}
                for h in hist[-24:]
            ],
        }

    results = await asyncio.gather(*[_fetch_one(n) for n in names], return_exceptions=True)
    items = []
    for res in results:
        if isinstance(res, Exception):
            items.append({"error": str(res)})
        else:
            items.append(res)
    return {"standard": STANDARD_NAME, "count": len(items), "cities": items}


@router.post("/cities/compare", tags=["Comparison"])
async def compare_cities_post(
    payload: CityCompareRequest,
    db: Session = Depends(get_db),
):
    async def _fetch_item(item: Dict[str, Any]):
        lat = float(item["latitude"])
        lon = float(item["longitude"])
        curr = await _build_current_response(db, lat, lon, item.get("name"), item.get("state"), item.get("country"))
        hist = await data_provider.fetch_history_open_meteo(lat, lon, days=1, db=db)
        return {
            **curr,
            "trend_24h": [
                {"observed_at": h["observed_at"], "aqi": h["aqi"], "pm25": h["pm25"], "pm10": h["pm10"]}
                for h in hist[-24:]
            ],
        }

    results = await asyncio.gather(*[_fetch_item(x) for x in payload.locations], return_exceptions=True)
    items = [{"error": str(r)} if isinstance(r, Exception) else r for r in results]
    return {"standard": STANDARD_NAME, "count": len(items), "cities": items}


@router.get("/map/cities", tags=["Map"])
async def get_map_cities(db: Session = Depends(get_db)):
    """Return real-time AQI snapshots for reference Indian cities for map markers."""
    cities = db.query(Location).all()
    if not cities:
        cities = [
            get_or_create_location(
                db, c["name"], c["country"], c["latitude"], c["longitude"],
                state=c.get("state"), country_code=c.get("country_code"),
                tz_name=c.get("timezone"), is_default=c.get("is_default", False),
            )
            for c in DEFAULT_INDIAN_CITIES
        ]

    # Limit to 12 reference cities to stay fast & polite to Open-Meteo
    cities = cities[:12]

    async def _load(loc: Location):
        try:
            raw = await data_provider.fetch_current(loc.latitude, loc.longitude, db=db)
            calc = raw["aqi_result"]
            return {
                "location": _loc_dict(loc),
                "aqi": calc.aqi,
                "category": calc.category,
                "color": calc.color,
                "dominant_pollutant_label": calc.dominant_pollutant_label,
                "pm25": raw["concentrations"].get("pm25"),
                "pm10": raw["concentrations"].get("pm10"),
                "temperature": raw["weather"].get("temperature"),
                "humidity": raw["weather"].get("humidity"),
                "observed_at": raw["observed_at"],
                "source": raw["source"],
            }
        except Exception as exc:
            logger.warning("Map fetch failed for %s: %s", loc.name, exc)
            return None

    fetched = await asyncio.gather(*[_load(c) for c in cities])
    valid = [x for x in fetched if x is not None]
    return {
        "standard": STANDARD_NAME,
        "count": len(valid),
        "note": "Displays city-level air quality snapshots from Open-Meteo CAMS atmospheric model (not physical CPCB ground station coordinates).",
        "markers": valid,
    }


@router.get("/analytics/summary", tags=["Analytics"])
async def analytics_summary(
    latitude: float = Query(28.6139, ge=-90.0, le=90.0),
    longitude: float = Query(77.2090, ge=-180.0, le=180.0),
    name: Optional[str] = Query(None, max_length=150),
    db: Session = Depends(get_db),
):
    loc = await _resolve_location(db, latitude, longitude, name)
    rows_30d = await data_provider.fetch_history_open_meteo(loc.latitude, loc.longitude, days=30, db=db)
    summary_24h = _compute_summary(rows_30d[-24:])
    summary_7d = _compute_summary(rows_30d[-168:])
    summary_30d = _compute_summary(rows_30d)

    # Monthly averages grouped by YYYY-MM
    by_month: Dict[str, List[Dict[str, Any]]] = {}
    for r in rows_30d:
        mkey = r["observed_at"].strftime("%Y-%m")
        by_month.setdefault(mkey, []).append(r)
    monthly = [
        {"month": mk, **_compute_summary(vals)}
        for mk, vals in sorted(by_month.items())
    ]

    # Category distribution over 30d
    dist: Dict[str, int] = {}
    for r in rows_30d:
        cat = r["category"]
        dist[cat] = dist.get(cat, 0) + 1

    return {
        "location": _loc_dict(loc),
        "standard": STANDARD_NAME,
        "source": rows_30d[0]["source"] if rows_30d else "Open-Meteo Air Quality API",
        "window_24h": summary_24h,
        "window_7d": summary_7d,
        "window_30d": summary_30d,
        "monthly_averages": monthly,
        "category_distribution_30d": dist,
        "stored_readings_count": db.query(AQIReading).filter(AQIReading.location_id == loc.id).count(),
    }


@router.get("/models/performance", tags=["Predictions"])
def get_model_performance(db: Session = Depends(get_db)):
    meta = forecast_service.get_model_meta()
    db_models = (
        db.query(PredictionModel)
        .filter(PredictionModel.is_active == True)
        .order_by(PredictionModel.horizon_hours)
        .all()
    )
    return {
        **meta,
        "registered_models": [
            {
                "id": m.id,
                "name": m.name,
                "version": m.version,
                "horizon_hours": m.horizon_hours,
                "mae": m.mae,
                "rmse": m.rmse,
                "r2": m.r2,
                "training_records": m.training_records,
                "trained_at": m.trained_at.isoformat() if m.trained_at else None,
            }
            for m in db_models
        ],
    }


@router.get("/recommendations", tags=["Health"])
def health_recommendations_endpoint(
    aqi: Optional[int] = Query(None, ge=0, le=500),
):
    if aqi is not None:
        return get_health_recommendations(aqi)
    return {
        "standard": STANDARD_NAME,
        "categories": [
            get_health_recommendations(val)
            for val in [25, 75, 150, 250, 350, 450]
        ],
    }


@router.get("/alerts", tags=["Alerts"])
def get_alerts(limit: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    rows = db.query(Alert).order_by(desc(Alert.created_at)).limit(limit).all()
    return [
        {
            "id": a.id,
            "location_id": a.location_id,
            "threshold_aqi": a.threshold_aqi,
            "observed_aqi": a.observed_aqi,
            "category": get_category_info(a.observed_aqi)[0],
            "message": a.message,
            "created_at": a.created_at,
        }
        for a in rows
    ]


# ---- Authentication & User Preferences ----

@router.post("/auth/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED, tags=["Auth"])
def register_user(payload: RegisterRequest, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == payload.email.lower()).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    user = User(
        name=payload.name.strip(),
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.flush()
    db.add(UserPreference(user_id=user.id))
    db.commit()
    db.refresh(user)
    token = create_access_token(user.id)
    return {
        "access_token": token,
        "user": {"id": user.id, "name": user.name, "email": user.email},
    }


@router.post("/auth/login", response_model=TokenResponse, tags=["Auth"])
def login_user(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Incorrect email or password.")
    token = create_access_token(user.id)
    return {
        "access_token": token,
        "user": {"id": user.id, "name": user.name, "email": user.email},
    }


@router.get("/auth/me", tags=["Auth"])
def get_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    pref = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "preferences": {
            "theme": pref.theme if pref else "light",
            "refresh_interval_seconds": pref.refresh_interval_seconds if pref else 300,
            "alert_threshold_aqi": pref.alert_threshold_aqi if pref else 200,
            "temperature_unit": pref.temperature_unit if pref else "C",
            "default_location_id": pref.default_location_id if pref else None,
        },
    }


@router.put("/preferences", tags=["Auth"])
def update_preferences(
    payload: PreferenceUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pref = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
    if not pref:
        pref = UserPreference(user_id=user.id)
        db.add(pref)
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(pref, field, val)
    db.commit()
    db.refresh(pref)
    return {
        "theme": pref.theme,
        "refresh_interval_seconds": pref.refresh_interval_seconds,
        "alert_threshold_aqi": pref.alert_threshold_aqi,
        "temperature_unit": pref.temperature_unit,
        "default_location_id": pref.default_location_id,
    }


@router.post("/favorites", status_code=201, tags=["Favorites"])
def add_favorite(
    payload: FavoriteRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    loc = db.get(Location, payload.location_id)
    if not loc:
        raise HTTPException(status_code=404, detail="Location not found.")
    if db.query(FavoriteCity).filter_by(user_id=user.id, location_id=loc.id).first():
        raise HTTPException(status_code=409, detail="Location already in favorites.")
    db.add(FavoriteCity(user_id=user.id, location_id=loc.id))
    db.commit()
    return {"message": "Saved to favorites.", "location": _loc_dict(loc)}


@router.get("/favorites", tags=["Favorites"])
def list_favorites(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    favs = db.query(FavoriteCity).filter_by(user_id=user.id).all()
    ids = [f.location_id for f in favs]
    if not ids:
        return []
    locs = db.query(Location).filter(Location.id.in_(ids)).all()
    return [_loc_dict(l) for l in locs]


@router.delete("/favorites/{location_id}", status_code=204, tags=["Favorites"])
def remove_favorite(
    location_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    fav = db.query(FavoriteCity).filter_by(user_id=user.id, location_id=location_id).first()
    if not fav:
        raise HTTPException(status_code=404, detail="Favorite not found.")
    db.delete(fav)
    db.commit()
