"""Integration tests for FastAPI endpoints, DB operations, validation, and ML inference."""

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.session import Base, get_db
from app.main import app
from app.ml.inference.predictor import forecast_service
from app.models.models import Location
from app.repositories.aqi_repository import get_or_create_location, save_aqi_reading
from app.services.aqi_calculator import calculate_cpcb_aqi
from app.services.data_provider import format_pollutant_details


# Isolated in-memory SQLite DB for tests
test_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(autouse=True)
def reset_db():
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    app.dependency_overrides[get_db] = override_get_db
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def client():
    return TestClient(app)


def _mock_current_payload():
    concs = {"pm25": 95.0, "pm10": 180.0, "no2": 48.0, "so2": 14.0, "co": 1.4, "o3": 62.0, "nh3": None, "pb": None}
    calc = calculate_cpcb_aqi(concs)
    return {
        "aqi_result": calc,
        "concentrations": concs,
        "pollutants": format_pollutant_details(concs, calc.sub_indices),
        "weather": {"temperature": 24.5, "humidity": 52.0, "pressure": 1012.0, "wind_speed": 11.2, "wind_direction": 210.0},
        "observed_at": datetime(2026, 12, 26, 5, 0, tzinfo=timezone.utc),
        "fetched_at": datetime(2026, 12, 26, 5, 1, tzinfo=timezone.utc),
        "source": "Open-Meteo Air Quality API (CAMS model)",
        "standard": "CPCB India National AQI",
        "is_cached": False,
        "is_stale": False,
    }


def _mock_history_rows(hours: int = 96):
    now = datetime(2026, 12, 26, 5, 0, tzinfo=timezone.utc)
    rows = []
    for i in range(hours):
        dt = now - timedelta(hours=hours - 1 - i)
        pm25 = 80.0 + (i % 12) * 3.0
        pm10 = 150.0 + (i % 10) * 5.0
        no2 = 40.0 + (i % 8) * 2.0
        so2 = 12.0
        co = 1.1
        o3 = 55.0
        calc = calculate_cpcb_aqi({"pm25": pm25, "pm10": pm10, "no2": no2, "so2": so2, "co": co, "o3": o3})
        rows.append({
            "observed_at": dt,
            "aqi": calc.aqi,
            "category": calc.category,
            "color": calc.color,
            "dominant_pollutant": calc.dominant_pollutant_label,
            "is_valid_aqi": calc.is_valid,
            "pm25": pm25,
            "pm10": pm10,
            "no2": no2,
            "so2": so2,
            "co": co,
            "o3": o3,
            "temperature": 22.0 + (i % 6),
            "humidity": 55.0,
            "pressure": 1011.0,
            "wind_speed": 9.5,
            "wind_direction": 180.0,
            "source": "Open-Meteo Air Quality API (CAMS model)",
            "data_kind": "observed",
        })
    return rows


class TestAPIEndpoints:
    def test_health_endpoint(self, client):
        resp = client.get("/api/v1/health")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "healthy"
        assert body["standard"] == "CPCB India National AQI"

    def test_invalid_coordinates_rejected(self, client):
        resp = client.get("/api/v1/aqi/current?latitude=999&longitude=77.2")
        assert resp.status_code == 422
        assert resp.json()["error"]["code"] == "VALIDATION_ERROR"

    def test_current_aqi_and_deduplication(self, client):
        with patch("app.api.routes.v1.data_provider.fetch_current", new=AsyncMock(return_value=_mock_current_payload())):
            r1 = client.get("/api/v1/aqi/current?latitude=28.6139&longitude=77.2090&name=New+Delhi")
            r2 = client.get("/api/v1/aqi/current?latitude=28.6139&longitude=77.2090&name=New+Delhi")
        assert r1.status_code == 200
        assert r2.status_code == 200
        data = r1.json()
        assert data["is_valid_aqi"] is True
        assert data["category"] == "Poor"
        assert data["dominant_pollutant_label"] == "PM2.5"
        assert data["standard"] == "CPCB India National AQI"
        assert len(data["pollutants"]) == 8

        # Verify DB deduplication stored only 1 reading for same (location, observed_at, source)
        db = TestingSessionLocal()
        from app.models.models import AQIReading
        assert db.query(AQIReading).count() == 1
        db.close()

    def test_missing_data_returns_aqi_unavailable(self, client):
        incomplete = _mock_current_payload()
        incomplete["concentrations"] = {"pm25": 45.0, "pm10": None, "no2": None, "so2": None, "co": None, "o3": None}
        calc = calculate_cpcb_aqi(incomplete["concentrations"])
        incomplete["aqi_result"] = calc
        incomplete["pollutants"] = format_pollutant_details(incomplete["concentrations"], calc.sub_indices)

        with patch("app.api.routes.v1.data_provider.fetch_current", new=AsyncMock(return_value=incomplete)):
            r = client.get("/api/v1/aqi/current?latitude=28.6139&longitude=77.2090&name=TestCity")
        assert r.status_code == 200
        body = r.json()
        assert body["is_valid_aqi"] is False
        assert body["aqi"] is None
        assert body["category"] == "AQI unavailable"

    def test_history_endpoint(self, client):
        with patch("app.api.routes.v1.data_provider.fetch_history_open_meteo", new=AsyncMock(return_value=_mock_history_rows(24))):
            r = client.get("/api/v1/aqi/history?latitude=19.076&longitude=72.8777&days=1&name=Mumbai")
        assert r.status_code == 200
        body = r.json()
        assert body["available_count"] == 24
        assert body["summary"]["avg_aqi"] is not None

    def test_forecast_endpoint_with_invalid_horizon(self, client):
        r = client.get("/api/v1/aqi/forecast?latitude=28.6139&longitude=77.2090&horizon=7")
        assert r.status_code == 400

    def test_forecast_endpoint_structure(self, client):
        with patch("app.api.routes.v1.data_provider.fetch_history_open_meteo", new=AsyncMock(return_value=_mock_history_rows(96))):
            r = client.get("/api/v1/aqi/forecast?latitude=28.6139&longitude=77.2090&horizon=48&name=New+Delhi")
        assert r.status_code == 200
        body = r.json()
        assert "model" in body
        if body["model"]["is_trained"]:
            assert len(body["forecasts"]) == 5
            assert all("predicted_aqi" in f for f in body["forecasts"])
            assert all(0 <= f["predicted_aqi"] <= 500 for f in body["forecasts"])

    def test_recommendations_endpoint(self, client):
        r = client.get("/api/v1/recommendations?aqi=320")
        assert r.status_code == 200
        assert r.json()["category"] == "Very Poor"
        assert "asthma" in r.json()["groups"]

    def test_auth_and_favorites_flow(self, client):
        reg = client.post("/api/v1/auth/register", json={
            "name": "Test User",
            "email": "test@aerosense.ai",
            "password": "StrongPassword123!",
        })
        assert reg.status_code == 201
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        db = TestingSessionLocal()
        loc = get_or_create_location(db, "Pune", "India", 18.5204, 73.8567, state="Maharashtra")
        loc_id = loc.id
        db.close()

        fav = client.post("/api/v1/favorites", json={"location_id": loc_id}, headers=headers)
        assert fav.status_code == 201

        lst = client.get("/api/v1/favorites", headers=headers)
        assert lst.status_code == 200
        assert len(lst.json()) == 1

        pref = client.put("/api/v1/preferences", json={"theme": "dark", "alert_threshold_aqi": 150}, headers=headers)
        assert pref.status_code == 200
        assert pref.json()["theme"] == "dark"

    def test_prediction_service_handles_missing_features(self):
        rows = _mock_history_rows(48)
        for r in rows:
            r["pressure"] = None
            r["wind_direction"] = None
        result = forecast_service.predict(rows, 28.6139, 77.2090, horizons=[1, 24])
        if result["is_trained"]:
            assert len(result["forecasts"]) == 2
            assert all(0 <= p["predicted_aqi"] <= 500 for p in result["forecasts"])
