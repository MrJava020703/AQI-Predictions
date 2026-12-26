"""
Genuine live & historical air quality and weather data provider.

Primary source (no API key required):
  - Open-Meteo Air Quality API: https://air-quality-api.open-meteo.com/v1/air-quality
  - Open-Meteo Weather API:     https://api.open-meteo.com/v1/forecast
  - Open-Meteo Geocoding API:   https://geocoding-api.open-meteo.com/v1/search

Optional source (when OPENWEATHER_API_KEY / AQI_API_KEY is configured):
  - OpenWeather Air Pollution API: https://api.openweathermap.org/data/2.5/air_pollution

NEVER returns fabricated/dummy readings as live data.
"""

from __future__ import annotations

import asyncio
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ExternalAPIError
from app.core.logging import logger
from app.models.models import APILog
from app.services.aqi_calculator import (
    POLLUTANT_META,
    STANDARD_NAME,
    calculate_cpcb_aqi,
    convert_co_ug_to_mg,
)
from app.utils.cache import api_cache

OPEN_METEO_SOURCE = "Open-Meteo Air Quality API (CAMS model)"
OPENWEATHER_SOURCE = "OpenWeather Air Pollution API"

# Curated Indian reference cities for instant default suggestions & comparison
DEFAULT_INDIAN_CITIES: List[Dict[str, Any]] = [
    {"name": "New Delhi", "state": "Delhi", "country": "India", "country_code": "IN", "latitude": 28.6139, "longitude": 77.2090, "timezone": "Asia/Kolkata", "is_default": True},
    {"name": "Mumbai", "state": "Maharashtra", "country": "India", "country_code": "IN", "latitude": 19.0760, "longitude": 72.8777, "timezone": "Asia/Kolkata", "is_default": False},
    {"name": "Bengaluru", "state": "Karnataka", "country": "India", "country_code": "IN", "latitude": 12.9716, "longitude": 77.5946, "timezone": "Asia/Kolkata", "is_default": False},
    {"name": "Kolkata", "state": "West Bengal", "country": "India", "country_code": "IN", "latitude": 22.5726, "longitude": 88.3639, "timezone": "Asia/Kolkata", "is_default": False},
    {"name": "Hyderabad", "state": "Telangana", "country": "India", "country_code": "IN", "latitude": 17.3850, "longitude": 78.4867, "timezone": "Asia/Kolkata", "is_default": False},
    {"name": "Chennai", "state": "Tamil Nadu", "country": "India", "country_code": "IN", "latitude": 13.0827, "longitude": 80.2707, "timezone": "Asia/Kolkata", "is_default": False},
    {"name": "Pune", "state": "Maharashtra", "country": "India", "country_code": "IN", "latitude": 18.5204, "longitude": 73.8567, "timezone": "Asia/Kolkata", "is_default": False},
    {"name": "Ahmedabad", "state": "Gujarat", "country": "India", "country_code": "IN", "latitude": 23.0225, "longitude": 72.5714, "timezone": "Asia/Kolkata", "is_default": False},
    {"name": "Jaipur", "state": "Rajasthan", "country": "India", "country_code": "IN", "latitude": 26.9124, "longitude": 75.7873, "timezone": "Asia/Kolkata", "is_default": False},
    {"name": "Lucknow", "state": "Uttar Pradesh", "country": "India", "country_code": "IN", "latitude": 26.8467, "longitude": 80.9462, "timezone": "Asia/Kolkata", "is_default": False},
    {"name": "Noida", "state": "Uttar Pradesh", "country": "India", "country_code": "IN", "latitude": 28.5355, "longitude": 77.3910, "timezone": "Asia/Kolkata", "is_default": False},
    {"name": "Patna", "state": "Bihar", "country": "India", "country_code": "IN", "latitude": 25.5941, "longitude": 85.1376, "timezone": "Asia/Kolkata", "is_default": False},
]


def _log_api_call(
    db: Optional[Session],
    provider: str,
    endpoint: str,
    status_code: Optional[int],
    duration_ms: float,
    success: bool,
    error_message: Optional[str] = None,
) -> None:
    if db is None:
        return
    try:
        entry = APILog(
            provider=provider,
            endpoint=endpoint,
            status_code=status_code,
            duration_ms=round(duration_ms, 2),
            success=success,
            error_message=error_message[:500] if error_message else None,
        )
        db.add(entry)
        db.commit()
    except Exception:
        db.rollback()


def _parse_iso_utc(value: str) -> datetime:
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _round_coord(val: float) -> float:
    return round(float(val), 4)


def _rolling_mean(values: List[Optional[float]], idx: int, window: int) -> Optional[float]:
    start = max(0, idx - window + 1)
    slice_vals = [float(v) for v in values[start : idx + 1] if v is not None]
    # Require at least 50% of window (minimum 1) when historical series starts
    if not slice_vals:
        return None
    if len(slice_vals) < max(1, min(window, idx + 1) // 2):
        return None
    return round(sum(slice_vals) / len(slice_vals), 3)


def format_pollutant_details(
    concentrations: Dict[str, Optional[float]],
    sub_indices: Dict[str, int],
) -> List[Dict[str, Any]]:
    details = []
    for code in ["pm25", "pm10", "no2", "so2", "co", "o3", "nh3", "pb"]:
        meta = POLLUTANT_META[code]
        conc = concentrations.get(code)
        si = sub_indices.get(code)
        details.append({
            "code": code,
            "label": meta["label"],
            "full_name": meta["full_name"],
            "concentration": round(conc, 2) if conc is not None else None,
            "unit": meta["unit"],
            "averaging_period": meta["averaging_period"],
            "sub_index": si,
            "available": conc is not None,
        })
    return details


class AirQualityDataProvider:
    def __init__(self) -> None:
        self.settings = get_settings()

    async def _get_json(
        self,
        client: httpx.AsyncClient,
        url: str,
        params: Dict[str, Any],
        provider: str,
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        last_exc: Optional[Exception] = None
        for attempt in range(self.settings.http_max_retries + 1):
            t0 = time.perf_counter()
            try:
                resp = await client.get(url, params=params)
                dur = (time.perf_counter() - t0) * 1000
                if resp.status_code == 200:
                    _log_api_call(db, provider, url, resp.status_code, dur, True)
                    return resp.json()
                err_msg = f"HTTP {resp.status_code}: {resp.text[:200]}"
                _log_api_call(db, provider, url, resp.status_code, dur, False, err_msg)
                last_exc = ExternalAPIError(err_msg, source=provider)
                if resp.status_code in (429, 500, 502, 503, 504) and attempt < self.settings.http_max_retries:
                    await asyncio.sleep(0.6 * (attempt + 1))
                    continue
                raise last_exc
            except (httpx.TimeoutException, httpx.ConnectError, httpx.NetworkError) as exc:
                dur = (time.perf_counter() - t0) * 1000
                _log_api_call(db, provider, url, None, dur, False, str(exc))
                last_exc = ExternalAPIError(f"{provider} request failed: {exc}", source=provider)
                if attempt < self.settings.http_max_retries:
                    await asyncio.sleep(0.6 * (attempt + 1))
                    continue
        raise last_exc or ExternalAPIError(f"{provider} unavailable", source=provider)

    async def search_locations(
        self,
        query: str,
        limit: int = 10,
        db: Optional[Session] = None,
    ) -> List[Dict[str, Any]]:
        q = query.strip()
        if not q:
            return []
        cache_key = f"geo:{q.lower()}:{limit}"
        cached = api_cache.get(cache_key)
        if cached is not None:
            return cached

        async with httpx.AsyncClient(timeout=self.settings.http_timeout_seconds) as client:
            data = await self._get_json(
                client,
                self.settings.open_meteo_geo_url,
                {"name": q, "count": limit, "language": "en", "format": "json"},
                provider="open_meteo_geocoding",
                db=db,
            )

        results: List[Dict[str, Any]] = []
        for item in data.get("results", []) or []:
            results.append({
                "name": item.get("name", q),
                "state": item.get("admin1"),
                "country": item.get("country", "Unknown"),
                "country_code": item.get("country_code"),
                "latitude": _round_coord(item["latitude"]),
                "longitude": _round_coord(item["longitude"]),
                "timezone": item.get("timezone"),
                "population": item.get("population"),
            })
        api_cache.set(cache_key, results, ttl_seconds=1800)
        return results

    async def reverse_resolve_name(
        self,
        latitude: float,
        longitude: float,
    ) -> Tuple[str, Optional[str], str]:
        """Match nearest known Indian reference city within ~35 km, otherwise return formatted coordinates."""
        lat_r, lon_r = float(latitude), float(longitude)
        best = None
        best_dist = 1e9
        for city in DEFAULT_INDIAN_CITIES:
            dist = ((city["latitude"] - lat_r) ** 2 + (city["longitude"] - lon_r) ** 2) ** 0.5
            if dist < best_dist:
                best_dist = dist
                best = city
        if best and best_dist <= 0.35:
            return best["name"], best.get("state"), best["country"]
        return f"{lat_r:.2f}°N, {lon_r:.2f}°E" if lat_r >= 0 else f"{abs(lat_r):.2f}°S, {lon_r:.2f}°E", None, "Coordinates"

    async def fetch_current_open_meteo(
        self,
        latitude: float,
        longitude: float,
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        lat = _round_coord(latitude)
        lon = _round_coord(longitude)
        cache_key = f"current:om:{lat}:{lon}"
        cached = api_cache.get(cache_key)
        if cached is not None:
            return {**cached, "is_cached": True}

        aq_params = {
            "latitude": lat,
            "longitude": lon,
            "current": "pm10,pm2_5,carbon_monoxide,nitrogen_dioxide,sulphur_dioxide,ozone",
            "hourly": "pm10,pm2_5,carbon_monoxide,nitrogen_dioxide,sulphur_dioxide,ozone",
            "past_days": 1,
            "forecast_days": 1,
            "timezone": "UTC",
        }
        weather_params = {
            "latitude": lat,
            "longitude": lon,
            "current": "temperature_2m,relative_humidity_2m,surface_pressure,wind_speed_10m,wind_direction_10m",
            "timezone": "UTC",
        }

        async with httpx.AsyncClient(timeout=self.settings.http_timeout_seconds) as client:
            aq_task = self._get_json(client, self.settings.open_meteo_aq_url, aq_params, "open_meteo_aq", db)
            wx_task = self._get_json(client, self.settings.open_meteo_weather_url, weather_params, "open_meteo_weather", db)
            aq_data, wx_data = await asyncio.gather(aq_task, wx_task)

        aq_current = aq_data.get("current", {}) or {}
        wx_current = wx_data.get("current", {}) or {}
        observed_str = aq_current.get("time") or wx_current.get("time")
        observed_at = _parse_iso_utc(observed_str) if observed_str else datetime.now(timezone.utc)

        # Prefer CPCB-aligned rolling 24h (PM/NO2/SO2) and 8h (CO/O3) averages from hourly data
        hourly = aq_data.get("hourly", {}) or {}
        h_times: List[str] = hourly.get("time", []) or []
        idx = len(h_times) - 1
        if observed_str and observed_str in h_times:
            idx = h_times.index(observed_str)
        elif h_times:
            now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:00")
            candidates = [i for i, t in enumerate(h_times) if t <= now_iso]
            if candidates:
                idx = candidates[-1]

        def _pick_avg(key: str, window: int, current_key: str, convert_co: bool = False) -> Optional[float]:
            arr = hourly.get(key)
            val = None
            if arr and idx >= 0:
                val = _rolling_mean(arr, idx, window)
            if val is None:
                val = aq_current.get(current_key)
            if val is None:
                return None
            return convert_co_ug_to_mg(val) if convert_co else round(float(val), 2)

        # CPCB official averaging periods: 24-hr for PM2.5, PM10, NO2, SO2; 8-hr for CO, O3
        concentrations: Dict[str, Optional[float]] = {
            "pm25": _pick_avg("pm2_5", 24, "pm2_5"),
            "pm10": _pick_avg("pm10", 24, "pm10"),
            "no2": _pick_avg("nitrogen_dioxide", 24, "nitrogen_dioxide"),
            "so2": _pick_avg("sulphur_dioxide", 24, "sulphur_dioxide"),
            "co": _pick_avg("carbon_monoxide", 8, "carbon_monoxide", convert_co=True),
            "o3": _pick_avg("ozone", 8, "ozone"),
            "nh3": None,  # Open-Meteo CAMS does not provide NH3
            "pb": None,   # Open-Meteo CAMS does not provide Pb
        }

        calc = calculate_cpcb_aqi(concentrations)
        payload = {
            "aqi_result": calc,
            "concentrations": concentrations,
            "pollutants": format_pollutant_details(concentrations, calc.sub_indices),
            "weather": {
                "temperature": wx_current.get("temperature_2m"),
                "humidity": wx_current.get("relative_humidity_2m"),
                "pressure": wx_current.get("surface_pressure"),
                "wind_speed": wx_current.get("wind_speed_10m"),
                "wind_direction": wx_current.get("wind_direction_10m"),
            },
            "observed_at": observed_at,
            "fetched_at": datetime.now(timezone.utc),
            "source": OPEN_METEO_SOURCE,
            "standard": STANDARD_NAME,
            "is_cached": False,
            "is_stale": False,
        }
        api_cache.set(cache_key, payload, ttl_seconds=self.settings.cache_ttl_seconds)
        return payload

    async def fetch_current_openweather(
        self,
        latitude: float,
        longitude: float,
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        key = self.settings.effective_openweather_key
        if not key:
            raise ExternalAPIError("OpenWeather API key is not configured.", source="openweather")

        lat = _round_coord(latitude)
        lon = _round_coord(longitude)
        cache_key = f"current:ow:{lat}:{lon}"
        cached = api_cache.get(cache_key)
        if cached is not None:
            return {**cached, "is_cached": True}

        async with httpx.AsyncClient(timeout=self.settings.http_timeout_seconds) as client:
            aq_task = self._get_json(
                client,
                "https://api.openweathermap.org/data/2.5/air_pollution",
                {"lat": lat, "lon": lon, "appid": key},
                "openweather_aq",
                db,
            )
            wx_task = self._get_json(
                client,
                "https://api.openweathermap.org/data/2.5/weather",
                {"lat": lat, "lon": lon, "units": "metric", "appid": key},
                "openweather_weather",
                db,
            )
            aq_data, wx_data = await asyncio.gather(aq_task, wx_task)

        item = (aq_data.get("list") or [{}])[0]
        comp = item.get("components") or {}
        dt_ts = item.get("dt")
        observed_at = datetime.fromtimestamp(dt_ts, tz=timezone.utc) if dt_ts else datetime.now(timezone.utc)

        concentrations: Dict[str, Optional[float]] = {
            "pm25": comp.get("pm2_5"),
            "pm10": comp.get("pm10"),
            "no2": comp.get("no2"),
            "so2": comp.get("so2"),
            "co": convert_co_ug_to_mg(comp.get("co")),
            "o3": comp.get("o3"),
            "nh3": comp.get("nh3"),
            "pb": None,
        }
        calc = calculate_cpcb_aqi(concentrations)
        payload = {
            "aqi_result": calc,
            "concentrations": concentrations,
            "pollutants": format_pollutant_details(concentrations, calc.sub_indices),
            "weather": {
                "temperature": (wx_data.get("main") or {}).get("temp"),
                "humidity": (wx_data.get("main") or {}).get("humidity"),
                "pressure": (wx_data.get("main") or {}).get("pressure"),
                "wind_speed": (wx_data.get("wind") or {}).get("speed"),
                "wind_direction": (wx_data.get("wind") or {}).get("deg"),
            },
            "observed_at": observed_at,
            "fetched_at": datetime.now(timezone.utc),
            "source": OPENWEATHER_SOURCE,
            "standard": STANDARD_NAME,
            "is_cached": False,
            "is_stale": False,
        }
        api_cache.set(cache_key, payload, ttl_seconds=self.settings.cache_ttl_seconds)
        return payload

    async def fetch_current(
        self,
        latitude: float,
        longitude: float,
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        """Fetch live readings from Open-Meteo (default) or OpenWeather if selected/available."""
        mode = self.settings.data_mode.lower()
        if mode == "openweather" and self.settings.effective_openweather_key:
            try:
                return await self.fetch_current_openweather(latitude, longitude, db)
            except ExternalAPIError as exc:
                logger.warning("OpenWeather failed, falling back to Open-Meteo: %s", exc.message)
        return await self.fetch_current_open_meteo(latitude, longitude, db)

    async def fetch_history_open_meteo(
        self,
        latitude: float,
        longitude: float,
        days: int = 7,
        db: Optional[Session] = None,
    ) -> List[Dict[str, Any]]:
        """
        Fetch genuine historical hourly air quality and weather series from Open-Meteo.
        Supports up to 92 days via past_days parameter.
        """
        lat = _round_coord(latitude)
        lon = _round_coord(longitude)
        clamped_days = max(1, min(92, int(days)))
        cache_key = f"history:om:{lat}:{lon}:{clamped_days}"
        cached = api_cache.get(cache_key)
        if cached is not None:
            return cached

        end_date = datetime.now(timezone.utc).date()
        start_date = end_date - timedelta(days=clamped_days)

        aq_params = {
            "latitude": lat,
            "longitude": lon,
            "hourly": "pm10,pm2_5,carbon_monoxide,nitrogen_dioxide,sulphur_dioxide,ozone",
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "timezone": "UTC",
        }
        wx_params = {
            "latitude": lat,
            "longitude": lon,
            "hourly": "temperature_2m,relative_humidity_2m,surface_pressure,wind_speed_10m,wind_direction_10m",
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "timezone": "UTC",
        }

        async with httpx.AsyncClient(timeout=max(self.settings.http_timeout_seconds, 15.0)) as client:
            aq_data, wx_data = await asyncio.gather(
                self._get_json(client, self.settings.open_meteo_aq_url, aq_params, "open_meteo_aq_history", db),
                self._get_json(client, self.settings.open_meteo_weather_url, wx_params, "open_meteo_wx_history", db),
            )

        aq_h = aq_data.get("hourly", {}) or {}
        wx_h = wx_data.get("hourly", {}) or {}
        times: List[str] = aq_h.get("time", []) or []
        wx_times = {t: i for i, t in enumerate(wx_h.get("time", []) or [])}

        now_utc = datetime.now(timezone.utc)
        pm25_arr = aq_h.get("pm2_5", []) or []
        pm10_arr = aq_h.get("pm10", []) or []
        no2_arr = aq_h.get("nitrogen_dioxide", []) or []
        so2_arr = aq_h.get("sulphur_dioxide", []) or []
        co_arr = aq_h.get("carbon_monoxide", []) or []
        o3_arr = aq_h.get("ozone", []) or []

        temp_arr = wx_h.get("temperature_2m", []) or []
        hum_arr = wx_h.get("relative_humidity_2m", []) or []
        pres_arr = wx_h.get("surface_pressure", []) or []
        ws_arr = wx_h.get("wind_speed_10m", []) or []
        wd_arr = wx_h.get("wind_direction_10m", []) or []

        rows: List[Dict[str, Any]] = []
        for i, t_str in enumerate(times):
            obs_dt = _parse_iso_utc(t_str)
            if obs_dt > now_utc:
                continue  # Never include future forecast values in historical observations

            pm25_raw = pm25_arr[i] if i < len(pm25_arr) else None
            pm10_raw = pm10_arr[i] if i < len(pm10_arr) else None
            no2_raw = no2_arr[i] if i < len(no2_arr) else None
            so2_raw = so2_arr[i] if i < len(so2_arr) else None
            co_raw = co_arr[i] if i < len(co_arr) else None
            o3_raw = o3_arr[i] if i < len(o3_arr) else None

            # Use CPCB-aligned rolling windows where prior hours exist
            concs = {
                "pm25": _rolling_mean(pm25_arr, i, 24) if pm25_raw is not None else None,
                "pm10": _rolling_mean(pm10_arr, i, 24) if pm10_raw is not None else None,
                "no2": _rolling_mean(no2_arr, i, 24) if no2_raw is not None else None,
                "so2": _rolling_mean(so2_arr, i, 24) if so2_raw is not None else None,
                "co": convert_co_ug_to_mg(_rolling_mean(co_arr, i, 8)) if co_raw is not None else None,
                "o3": _rolling_mean(o3_arr, i, 8) if o3_raw is not None else None,
            }
            calc = calculate_cpcb_aqi(concs)
            wx_i = wx_times.get(t_str)

            rows.append({
                "observed_at": obs_dt,
                "aqi": calc.aqi,
                "category": calc.category,
                "color": calc.color,
                "dominant_pollutant": calc.dominant_pollutant_label,
                "is_valid_aqi": calc.is_valid,
                "pm25": round(float(pm25_raw), 2) if pm25_raw is not None else None,
                "pm10": round(float(pm10_raw), 2) if pm10_raw is not None else None,
                "no2": round(float(no2_raw), 2) if no2_raw is not None else None,
                "so2": round(float(so2_raw), 2) if so2_raw is not None else None,
                "co": convert_co_ug_to_mg(co_raw),
                "o3": round(float(o3_raw), 2) if o3_raw is not None else None,
                "sub_indices": calc.sub_indices,
                "temperature": temp_arr[wx_i] if wx_i is not None and wx_i < len(temp_arr) else None,
                "humidity": hum_arr[wx_i] if wx_i is not None and wx_i < len(hum_arr) else None,
                "pressure": pres_arr[wx_i] if wx_i is not None and wx_i < len(pres_arr) else None,
                "wind_speed": ws_arr[wx_i] if wx_i is not None and wx_i < len(ws_arr) else None,
                "wind_direction": wd_arr[wx_i] if wx_i is not None and wx_i < len(wd_arr) else None,
                "source": OPEN_METEO_SOURCE,
                "data_kind": "observed",
            })

        api_cache.set(cache_key, rows, ttl_seconds=900)
        return rows


data_provider = AirQualityDataProvider()
