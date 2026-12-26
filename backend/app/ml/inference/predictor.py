"""Reusable ML forecasting inference service using trained multi-horizon models."""

from __future__ import annotations

import json
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import joblib

from app.core.logging import logger
from app.ml.preprocessing.features import HORIZONS, build_inference_feature_row
from app.services.aqi_calculator import get_category_info

BACKEND_DIR = Path(__file__).resolve().parents[3]
MODELS_DIR = BACKEND_DIR / "trained_models"
MANIFEST_PATH = MODELS_DIR / "model_manifest.json"


class AQIForecastService:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._manifest: Optional[Dict[str, Any]] = None
        self._models: Dict[int, Any] = {}
        self._manifest_mtime: float = 0.0

    def _ensure_loaded(self) -> bool:
        if not MANIFEST_PATH.exists():
            return False
        mtime = MANIFEST_PATH.stat().st_mtime
        with self._lock:
            if self._manifest is not None and mtime == self._manifest_mtime:
                return True
            try:
                manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
                models: Dict[int, Any] = {}
                for h_str, info in manifest.get("horizons", {}).items():
                    model_path = MODELS_DIR / info["model_file"]
                    if model_path.exists():
                        models[int(h_str)] = joblib.load(model_path)
                if not models:
                    return False
                self._manifest = manifest
                self._models = models
                self._manifest_mtime = mtime
                logger.info("Loaded %d trained AeroSense forecast models (%s).", len(models), manifest.get("model_version"))
                return True
            except Exception as exc:
                logger.exception("Failed loading trained models: %s", exc)
                return False

    def get_model_meta(self) -> Dict[str, Any]:
        if not self._ensure_loaded() or not self._manifest:
            return {
                "model_name": "Not Trained",
                "algorithm": None,
                "model_version": "untrained",
                "is_trained": False,
                "mae": None,
                "rmse": None,
                "r2": None,
                "training_records": 0,
                "dataset_source": None,
                "trained_at": None,
                "evaluation_method": None,
                "limitation_note": "No trained forecasting model is loaded. Run backend/app/ml/training/fetch_dataset.py and train_pipeline.py.",
                "horizon_metrics": None,
                "candidates_comparison": None,
            }

        h24 = self._manifest.get("horizons", {}).get("24", {})
        summary = self._manifest.get("summary", {})
        algos = sorted({v["algorithm"] for v in self._manifest.get("horizons", {}).values()})
        return {
            "model_name": f"AeroSense Multi-Horizon Ensemble ({', '.join(algos)})",
            "algorithm": h24.get("algorithm") or (algos[0] if algos else None),
            "model_version": self._manifest.get("model_version", "v2.0"),
            "is_trained": True,
            "mae": summary.get("avg_mae"),
            "rmse": summary.get("avg_rmse"),
            "r2": summary.get("avg_r2"),
            "training_records": self._manifest.get("total_raw_records", 0),
            "dataset_source": self._manifest.get("dataset_source"),
            "trained_at": self._manifest.get("trained_at"),
            "evaluation_method": self._manifest.get("evaluation_method"),
            "limitation_note": self._manifest.get("limitation_note"),
            "horizon_metrics": self._manifest.get("horizons"),
            "candidates_comparison": self._manifest.get("candidates_comparison"),
        }

    def predict(
        self,
        history_rows: List[Dict[str, Any]],
        latitude: float,
        longitude: float,
        horizons: Optional[List[int]] = None,
    ) -> Dict[str, Any]:
        meta = self.get_model_meta()
        requested = [h for h in (horizons or HORIZONS) if h in HORIZONS]
        if not requested:
            requested = HORIZONS

        if not meta["is_trained"] or not self._manifest:
            return {
                "is_trained": False,
                "model": meta,
                "forecasts": [],
                "trend": "unavailable",
                "imputed_features": [],
            }

        medians = self._manifest.get("feature_medians", {})
        X, imputed = build_inference_feature_row(history_rows, latitude, longitude, medians)
        latest_obs = max(history_rows, key=lambda r: r["observed_at"])
        base_time: datetime = latest_obs["observed_at"]
        if base_time.tzinfo is None:
            base_time = base_time.replace(tzinfo=timezone.utc)
        observed_aqi = latest_obs.get("aqi")

        forecasts: List[Dict[str, Any]] = []
        for h in sorted(requested):
            model = self._models.get(h)
            info = self._manifest.get("horizons", {}).get(str(h))
            if model is None or info is None:
                continue
            raw_pred = float(model.predict(X)[0])
            pred_aqi = int(max(0, min(500, round(raw_pred))))
            q10 = float(info.get("residual_q10", 0.0))
            q90 = float(info.get("residual_q90", 0.0))
            lower = int(max(0, min(pred_aqi, round(raw_pred + q10))))
            upper = int(max(pred_aqi, min(500, round(raw_pred + q90))))
            cat, color, _ = get_category_info(pred_aqi)
            forecasts.append({
                "horizon_hours": h,
                "predicted_for": base_time + timedelta(hours=h),
                "predicted_aqi": pred_aqi,
                "category": cat,
                "color": color,
                "lower_bound": lower,
                "upper_bound": upper,
                "data_kind": "ml_forecast",
            })

        # Determine trend compared to observed AQI
        trend = "stable"
        if observed_aqi is not None and forecasts:
            ref = next((f["predicted_aqi"] for f in forecasts if f["horizon_hours"] == 24), forecasts[-1]["predicted_aqi"])
            diff = ref - observed_aqi
            if diff >= 15:
                trend = "worsening"
            elif diff <= -15:
                trend = "improving"

        return {
            "is_trained": True,
            "model": meta,
            "forecasts": forecasts,
            "trend": trend,
            "imputed_features": imputed,
        }


forecast_service = AQIForecastService()
