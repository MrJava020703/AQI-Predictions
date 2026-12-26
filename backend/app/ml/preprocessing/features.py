"""
Shared feature engineering for training and inference.
All lag and rolling features are strictly causal (no future leakage).
"""

from __future__ import annotations

import math
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd

HORIZONS: List[int] = [1, 6, 12, 24, 48]

FEATURE_COLUMNS: List[str] = [
    # Current pollutant observations
    "pm25",
    "pm10",
    "no2",
    "so2",
    "co",
    "o3",
    # Weather conditions
    "temperature",
    "humidity",
    "wind_speed",
    "pressure",
    "wind_sin",
    "wind_cos",
    # Temporal cyclical & calendar indicators
    "hour_sin",
    "hour_cos",
    "dow_sin",
    "dow_cos",
    "month_sin",
    "month_cos",
    "is_weekend",
    "season",
    # Location coordinates (lets a single multi-city model learn regional baselines)
    "latitude",
    "longitude",
    # Strictly causal AQI lags, rolling stats, and momentum
    "aqi",
    "aqi_lag1",
    "aqi_lag3",
    "aqi_lag6",
    "aqi_lag12",
    "aqi_lag24",
    "aqi_roll6",
    "aqi_roll12",
    "aqi_roll24",
    "pm25_lag1",
    "pm25_roll6",
    "pm25_roll24",
    "aqi_diff1",
    "aqi_diff6",
]


def _india_season(month: int) -> int:
    # 0=Winter (Dec-Feb), 1=Summer/Pre-monsoon (Mar-May), 2=Monsoon (Jun-Sep), 3=Post-monsoon (Oct-Nov)
    if month in (12, 1, 2):
        return 0
    if month in (3, 4, 5):
        return 1
    if month in (6, 7, 8, 9):
        return 2
    return 3


def build_features_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """
    Build strictly causal features per location ordered chronologically.
    Required columns: observed_at, location_key, aqi, pm25, pm10, no2, so2, co, o3,
                      temperature, humidity, wind_speed, wind_direction, pressure, latitude, longitude.
    """
    out_frames: List[pd.DataFrame] = []
    for _, grp in df.groupby("location_key", sort=False):
        g = grp.sort_values("observed_at").copy()
        ts = pd.to_datetime(g["observed_at"], utc=True)

        hour = ts.dt.hour
        dow = ts.dt.dayofweek
        month = ts.dt.month

        g["hour_sin"] = np.sin(2 * np.pi * hour / 24.0)
        g["hour_cos"] = np.cos(2 * np.pi * hour / 24.0)
        g["dow_sin"] = np.sin(2 * np.pi * dow / 7.0)
        g["dow_cos"] = np.cos(2 * np.pi * dow / 7.0)
        g["month_sin"] = np.sin(2 * np.pi * month / 12.0)
        g["month_cos"] = np.cos(2 * np.pi * month / 12.0)
        g["is_weekend"] = (dow >= 5).astype(float)
        g["season"] = month.map(_india_season).astype(float)

        wd_rad = np.deg2rad(pd.to_numeric(g["wind_direction"], errors="coerce").fillna(0.0))
        g["wind_sin"] = np.sin(wd_rad)
        g["wind_cos"] = np.cos(wd_rad)

        aqi_s = pd.to_numeric(g["aqi"], errors="coerce")
        pm25_s = pd.to_numeric(g["pm25"], errors="coerce")

        g["aqi_lag1"] = aqi_s.shift(1)
        g["aqi_lag3"] = aqi_s.shift(3)
        g["aqi_lag6"] = aqi_s.shift(6)
        g["aqi_lag12"] = aqi_s.shift(12)
        g["aqi_lag24"] = aqi_s.shift(24)

        g["aqi_roll6"] = aqi_s.rolling(6, min_periods=2).mean()
        g["aqi_roll12"] = aqi_s.rolling(12, min_periods=3).mean()
        g["aqi_roll24"] = aqi_s.rolling(24, min_periods=6).mean()

        g["pm25_lag1"] = pm25_s.shift(1)
        g["pm25_roll6"] = pm25_s.rolling(6, min_periods=2).mean()
        g["pm25_roll24"] = pm25_s.rolling(24, min_periods=6).mean()

        g["aqi_diff1"] = aqi_s - g["aqi_lag1"]
        g["aqi_diff6"] = aqi_s - g["aqi_lag6"]

        # Create direct multi-horizon targets strictly from future rows within the SAME location
        for h in HORIZONS:
            g[f"target_h{h}"] = aqi_s.shift(-h)

        out_frames.append(g)

    if not out_frames:
        return pd.DataFrame()
    return pd.concat(out_frames, ignore_index=True)


def build_inference_feature_row(
    history_rows: List[Dict],
    latitude: float,
    longitude: float,
    medians: Dict[str, float],
) -> Tuple[pd.DataFrame, List[str]]:
    """
    Build a single validated feature vector for the latest observation in history_rows.
    Returns (1-row DataFrame ordered by FEATURE_COLUMNS, list of imputed feature notes).
    """
    notes: List[str] = []
    if not history_rows:
        raise ValueError("No observation history available for inference.")

    df = pd.DataFrame(history_rows)
    df["location_key"] = "infer"
    df["latitude"] = float(latitude)
    df["longitude"] = float(longitude)

    for col in ["aqi", "pm25", "pm10", "no2", "so2", "co", "o3", "temperature", "humidity", "wind_speed", "wind_direction", "pressure"]:
        if col not in df.columns:
            df[col] = np.nan

    feat_df = build_features_dataframe(df)
    latest = feat_df.sort_values("observed_at").iloc[[-1]].copy()

    row_dict: Dict[str, float] = {}
    for col in FEATURE_COLUMNS:
        val = latest[col].iloc[0] if col in latest.columns else np.nan
        if pd.isna(val) or not math.isfinite(float(val)):
            fallback = float(medians.get(col, 0.0))
            row_dict[col] = fallback
            notes.append(col)
        else:
            row_dict[col] = float(val)

    return pd.DataFrame([row_dict], columns=FEATURE_COLUMNS), notes
