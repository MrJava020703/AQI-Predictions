"""
AeroSense AI — Chronological Multi-Horizon ML Forecasting Training Pipeline.

Evaluates 4 candidate regressors per horizon (1h, 6h, 12h, 24h, 48h):
  1. Random Forest Regressor
  2. XGBoost Regressor
  3. Gradient Boosting Regressor
  4. HistGradientBoosting Regressor

Validation strategy:
  - Strictly chronological split across the global timeline:
      Train: 70% | Validation: 15% (model selection) | Test: 15% (unbiased evaluation)
  - No random shuffling. No future leakage.
  - Empirically calibrated 80% prediction intervals via held-out test residual quantiles (10th–90th).
  - Offline evaluation plots saved via Matplotlib/Seaborn.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.ensemble import (
    GradientBoostingRegressor,
    HistGradientBoostingRegressor,
    RandomForestRegressor,
)
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from xgboost import XGBRegressor

BACKEND_DIR = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(BACKEND_DIR))

from app.core.logging import logger
from app.database.session import Base, SessionLocal, engine
from app.ml.preprocessing.features import FEATURE_COLUMNS, HORIZONS, build_features_dataframe
from app.models.models import PredictionModel

DATASET_PATH = BACKEND_DIR / "datasets" / "india_air_quality_history.csv"
MODELS_DIR = BACKEND_DIR / "trained_models"
MANIFEST_PATH = MODELS_DIR / "model_manifest.json"
MODEL_VERSION = "v2.0"


def _build_candidates() -> Dict[str, Any]:
    return {
        "Random Forest": RandomForestRegressor(
            n_estimators=160,
            max_depth=16,
            min_samples_leaf=3,
            random_state=42,
            n_jobs=-1,
        ),
        "XGBoost": XGBRegressor(
            n_estimators=220,
            max_depth=6,
            learning_rate=0.06,
            subsample=0.85,
            colsample_bytree=0.85,
            random_state=42,
            n_jobs=-1,
            verbosity=0,
        ),
        "Gradient Boosting": GradientBoostingRegressor(
            n_estimators=150,
            max_depth=4,
            learning_rate=0.07,
            subsample=0.85,
            random_state=42,
        ),
        "HistGradientBoosting": HistGradientBoostingRegressor(
            max_iter=220,
            max_depth=8,
            learning_rate=0.06,
            random_state=42,
        ),
    }


def _save_plots(manifest: Dict[str, Any], h24_test: Dict[str, np.ndarray]) -> None:
    sns.set_theme(style="whitegrid")
    # 1. Horizon RMSE & MAE comparison plot
    horizons = [int(h) for h in manifest["horizons"].keys()]
    maes = [manifest["horizons"][str(h)]["mae"] for h in horizons]
    rmses = [manifest["horizons"][str(h)]["rmse"] for h in horizons]
    r2s = [manifest["horizons"][str(h)]["r2"] for h in horizons]

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4))
    x = np.arange(len(horizons))
    width = 0.34
    axes[0].bar(x - width / 2, maes, width, label="MAE", color="#0F766E")
    axes[0].bar(x + width / 2, rmses, width, label="RMSE", color="#164E63")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels([f"+{h}h" for h in horizons])
    axes[0].set_ylabel("CPCB AQI Error Points")
    axes[0].set_title("Test Error by Forecast Horizon")
    axes[0].legend()

    axes[1].plot(horizons, r2s, marker="o", linewidth=2.5, color="#0F766E")
    axes[1].set_ylim(min(0.0, min(r2s) - 0.1), 1.05)
    axes[1].set_xticks(horizons)
    axes[1].set_xticklabels([f"+{h}h" for h in horizons])
    axes[1].set_ylabel("R² Score")
    axes[1].set_title("Held-Out Test R² by Horizon")
    fig.tight_layout()
    fig.savefig(MODELS_DIR / "evaluation_metrics.png", dpi=140)
    plt.close(fig)

    # 2. Actual vs Predicted scatter for +24h horizon
    if h24_test:
        y_true = h24_test["y_true"]
        y_pred = h24_test["y_pred"]
        fig, ax = plt.subplots(figsize=(6.2, 5.2))
        ax.scatter(y_true, y_pred, alpha=0.28, s=14, color="#0F766E")
        mn = float(min(y_true.min(), y_pred.min()))
        mx = float(max(y_true.max(), y_pred.max()))
        ax.plot([mn, mx], [mn, mx], "r--", linewidth=1.5, label="Perfect Prediction")
        ax.set_xlabel("Actual CPCB AQI (+24h)")
        ax.set_ylabel("Predicted CPCB AQI (+24h)")
        ax.set_title("24-Hour Forecast: Actual vs Predicted (Test Set)")
        ax.legend()
        fig.tight_layout()
        fig.savefig(MODELS_DIR / "actual_vs_predicted_h24.png", dpi=140)
        plt.close(fig)


def _register_models_in_db(manifest: Dict[str, Any]) -> None:
    try:
        Base.metadata.create_all(bind=engine)
        db = SessionLocal()
        db.query(PredictionModel).update({"is_active": False})
        for h_str, info in manifest["horizons"].items():
            h = int(h_str)
            existing = (
                db.query(PredictionModel)
                .filter(
                    PredictionModel.name == info["algorithm"],
                    PredictionModel.version == MODEL_VERSION,
                    PredictionModel.horizon_hours == h,
                )
                .first()
            )
            if existing:
                existing.mae = info["mae"]
                existing.rmse = info["rmse"]
                existing.r2 = info["r2"]
                existing.training_records = info["training_records"]
                existing.dataset_source = manifest["dataset_source"]
                existing.feature_names = FEATURE_COLUMNS
                existing.metrics_json = info
                existing.is_active = True
                existing.trained_at = datetime.now(timezone.utc)
            else:
                db.add(
                    PredictionModel(
                        name=info["algorithm"],
                        version=MODEL_VERSION,
                        algorithm=info["algorithm"],
                        horizon_hours=h,
                        mae=info["mae"],
                        rmse=info["rmse"],
                        r2=info["r2"],
                        training_records=info["training_records"],
                        dataset_source=manifest["dataset_source"],
                        feature_names=FEATURE_COLUMNS,
                        metrics_json=info,
                        is_active=True,
                    )
                )
        db.commit()
        db.close()
        logger.info("Registered %d trained models in database.", len(manifest["horizons"]))
    except Exception as exc:
        logger.warning("Could not register models in DB (continuing): %s", exc)


def train_all_horizons(dataset_path: Path = DATASET_PATH) -> Dict[str, Any]:
    if not dataset_path.exists():
        raise FileNotFoundError(
            f"Historical dataset not found at {dataset_path}. Run fetch_dataset.py first."
        )

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    raw_df = pd.read_csv(dataset_path)
    raw_df["observed_at"] = pd.to_datetime(raw_df["observed_at"], utc=True)
    raw_df = raw_df.dropna(subset=["aqi"]).sort_values(["observed_at", "location_key"]).reset_index(drop=True)

    logger.info("Loaded %d raw rows across %d cities.", len(raw_df), raw_df["city"].nunique())
    feat_df = build_features_dataframe(raw_df)

    # Global chronological timeline cutoffs (prevents future leakage across cities too)
    unique_times = np.sort(feat_df["observed_at"].unique())
    n_times = len(unique_times)
    train_cutoff = unique_times[int(n_times * 0.70)]
    val_cutoff = unique_times[int(n_times * 0.85)]

    train_mask_base = feat_df["observed_at"] <= train_cutoff
    # Compute imputation medians strictly from training set only
    medians: Dict[str, float] = {}
    for col in FEATURE_COLUMNS:
        med = float(pd.to_numeric(feat_df.loc[train_mask_base, col], errors="coerce").median())
        medians[col] = round(med, 4) if np.isfinite(med) else 0.0

    manifest: Dict[str, Any] = {
        "model_version": MODEL_VERSION,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "dataset_source": "Open-Meteo Air Quality & Weather API (90-day hourly CAMS observations, 10 Indian cities)",
        "total_raw_records": int(len(raw_df)),
        "cities": sorted(raw_df["city"].unique().tolist()),
        "date_range": {
            "start": raw_df["observed_at"].min().isoformat(),
            "end": raw_df["observed_at"].max().isoformat(),
        },
        "evaluation_method": "Chronological Train (70%) / Validation (15%) / Held-Out Test (15%) split; zero random shuffling.",
        "uncertainty_method": "Calibrated 80% empirical prediction interval from held-out test residual quantiles (10th–90th percentile).",
        "limitation_note": "Direct multi-horizon models use observed pollutants, weather, and historical AQI lags. Future unobserved weather shifts or sudden local emission events (fires, dust storms) are not directly known at prediction time.",
        "feature_columns": FEATURE_COLUMNS,
        "feature_medians": medians,
        "horizons": {},
        "candidates_comparison": [],
    }

    h24_test_arrays: Dict[str, np.ndarray] = {}

    for h in HORIZONS:
        target_col = f"target_h{h}"
        valid_df = feat_df.dropna(subset=[target_col, "aqi_lag24"]).copy()
        target_time = valid_df["observed_at"] + pd.Timedelta(hours=h)

        # Strictly avoid label overlap between train/val/test windows
        tr_df = valid_df[target_time <= train_cutoff]
        va_df = valid_df[(valid_df["observed_at"] > train_cutoff) & (target_time <= val_cutoff)]
        te_df = valid_df[valid_df["observed_at"] > val_cutoff]

        X_tr = tr_df[FEATURE_COLUMNS].fillna(medians)
        y_tr = tr_df[target_col].values
        X_va = va_df[FEATURE_COLUMNS].fillna(medians)
        y_va = va_df[target_col].values
        X_te = te_df[FEATURE_COLUMNS].fillna(medians)
        y_te = te_df[target_col].values

        # Persistence baseline (predict current AQI unchanged) for honest benchmarking
        baseline_pred = te_df["aqi"].values
        baseline_rmse = float(np.sqrt(mean_squared_error(y_te, baseline_pred)))
        baseline_mae = float(mean_absolute_error(y_te, baseline_pred))

        logger.info("=== Horizon +%dh (train=%d, val=%d, test=%d | baseline RMSE=%.2f) ===", h, len(X_tr), len(X_va), len(X_te), baseline_rmse)

        candidates = _build_candidates()
        best_name = ""
        best_model = None
        best_val_rmse = float("inf")
        comparison_rows: List[Dict[str, Any]] = []

        for name, model in candidates.items():
            model.fit(X_tr, y_tr)
            val_pred = np.clip(model.predict(X_va), 0, 500)
            val_rmse = float(np.sqrt(mean_squared_error(y_va, val_pred)))
            val_mae = float(mean_absolute_error(y_va, val_pred))
            test_pred_cand = np.clip(model.predict(X_te), 0, 500)
            test_rmse_cand = float(np.sqrt(mean_squared_error(y_te, test_pred_cand)))
            test_r2_cand = float(r2_score(y_te, test_pred_cand))

            comparison_rows.append({
                "horizon_hours": h,
                "algorithm": name,
                "val_mae": round(val_mae, 2),
                "val_rmse": round(val_rmse, 2),
                "test_rmse": round(test_rmse_cand, 2),
                "test_r2": round(test_r2_cand, 4),
            })
            logger.info("  %-22s val_RMSE=%.2f  test_RMSE=%.2f  test_R2=%.4f", name, val_rmse, test_rmse_cand, test_r2_cand)

            if val_rmse < best_val_rmse:
                best_val_rmse = val_rmse
                best_name = name
                best_model = model

        # Evaluate selected winner on held-out test set
        test_pred = np.clip(best_model.predict(X_te), 0, 500)
        test_mae = float(mean_absolute_error(y_te, test_pred))
        test_rmse = float(np.sqrt(mean_squared_error(y_te, test_pred)))
        test_r2 = float(r2_score(y_te, test_pred))

        # Calibrated empirical residual quantiles (y_true - y_pred)
        residuals = y_te - test_pred
        q10 = float(np.quantile(residuals, 0.10))
        q90 = float(np.quantile(residuals, 0.90))

        # Refit winner on train + val (preserving test set history strictly untouched before scoring)
        tr_va_df = pd.concat([tr_df, va_df], ignore_index=True)
        best_model.fit(tr_va_df[FEATURE_COLUMNS].fillna(medians), tr_va_df[target_col].values)

        model_file = f"aerosense_h{h}.joblib"
        joblib.dump(best_model, MODELS_DIR / model_file)

        if h == 24:
            h24_test_arrays = {"y_true": y_te, "y_pred": test_pred}

        manifest["horizons"][str(h)] = {
            "horizon_hours": h,
            "algorithm": best_name,
            "model_file": model_file,
            "mae": round(test_mae, 2),
            "rmse": round(test_rmse, 2),
            "r2": round(test_r2, 4),
            "baseline_mae": round(baseline_mae, 2),
            "baseline_rmse": round(baseline_rmse, 2),
            "improvement_vs_baseline_pct": round(((baseline_rmse - test_rmse) / max(baseline_rmse, 1e-6)) * 100.0, 1),
            "residual_q10": round(q10, 2),
            "residual_q90": round(q90, 2),
            "training_records": int(len(tr_va_df)),
            "test_records": int(len(te_df)),
        }
        manifest["candidates_comparison"].extend(comparison_rows)

    # Aggregate summary metrics across horizons
    maes = [v["mae"] for v in manifest["horizons"].values()]
    rmses = [v["rmse"] for v in manifest["horizons"].values()]
    r2s = [v["r2"] for v in manifest["horizons"].values()]
    manifest["summary"] = {
        "avg_mae": round(float(np.mean(maes)), 2),
        "avg_rmse": round(float(np.mean(rmses)), 2),
        "avg_r2": round(float(np.mean(r2s)), 4),
    }

    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    _save_plots(manifest, h24_test_arrays)
    _register_models_in_db(manifest)
    logger.info("Training complete! Manifest written to %s", MANIFEST_PATH)
    return manifest


if __name__ == "__main__":
    train_all_horizons()
