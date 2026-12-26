"""
Fetch genuine historical hourly air quality & weather datasets from Open-Meteo
for major Indian cities and compute exact CPCB India National AQI labels.

Output: backend/datasets/india_air_quality_history.csv
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pandas as pd

BACKEND_DIR = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(BACKEND_DIR))

from app.core.logging import logger
from app.services.data_provider import DEFAULT_INDIAN_CITIES, data_provider

DATASET_PATH = BACKEND_DIR / "datasets" / "india_air_quality_history.csv"


async def fetch_all_cities(days: int = 90) -> pd.DataFrame:
    cities = DEFAULT_INDIAN_CITIES[:10]
    all_rows = []

    for city in cities:
        logger.info("Fetching %d-day historical data for %s (%.4f, %.4f)...", days, city["name"], city["latitude"], city["longitude"])
        try:
            rows = await data_provider.fetch_history_open_meteo(
                latitude=city["latitude"],
                longitude=city["longitude"],
                days=days,
            )
            valid_count = 0
            for r in rows:
                if not r["is_valid_aqi"] or r["aqi"] is None:
                    continue
                valid_count += 1
                all_rows.append({
                    "location_key": city["name"].lower().replace(" ", "_"),
                    "city": city["name"],
                    "state": city.get("state"),
                    "country": city["country"],
                    "latitude": city["latitude"],
                    "longitude": city["longitude"],
                    "observed_at": r["observed_at"].isoformat(),
                    "aqi": r["aqi"],
                    "category": r["category"],
                    "dominant_pollutant": r["dominant_pollutant"],
                    "pm25": r["pm25"],
                    "pm10": r["pm10"],
                    "no2": r["no2"],
                    "so2": r["so2"],
                    "co": r["co"],
                    "o3": r["o3"],
                    "temperature": r["temperature"],
                    "humidity": r["humidity"],
                    "pressure": r["pressure"],
                    "wind_speed": r["wind_speed"],
                    "wind_direction": r["wind_direction"],
                    "source": r["source"],
                })
            logger.info("  -> %s: %d valid CPCB AQI hourly observations.", city["name"], valid_count)
        except Exception as exc:
            logger.warning("  -> Failed for %s: %s", city["name"], exc)

    df = pd.DataFrame(all_rows)
    if df.empty:
        raise RuntimeError("No historical data could be retrieved from Open-Meteo.")

    DATASET_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(DATASET_PATH, index=False)
    logger.info("Saved %d genuine historical observations to %s", len(df), DATASET_PATH)
    return df


if __name__ == "__main__":
    days_arg = int(sys.argv[1]) if len(sys.argv) > 1 else 90
    asyncio.run(fetch_all_cities(days=days_arg))
