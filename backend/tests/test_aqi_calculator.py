"""Unit tests for the official CPCB India National AQI calculation engine."""

import math
import pytest
from app.services.aqi_calculator import (
    calculate_cpcb_aqi,
    compute_sub_index,
    convert_co_ug_to_mg,
    get_category_info,
)


class TestCPCBSubIndices:
    @pytest.mark.parametrize(
        "pollutant,value,expected",
        [
            # PM2.5 official breakpoints (µg/m³, 24-hr)
            ("pm25", 0, 0),
            ("pm25", 30, 50),
            ("pm25", 45, 75),
            ("pm25", 60, 100),
            ("pm25", 75, 150),
            ("pm25", 90, 200),
            ("pm25", 105, 250),
            ("pm25", 120, 300),
            ("pm25", 185, 350),
            ("pm25", 250, 400),
            # PM10 official breakpoints (µg/m³, 24-hr)
            ("pm10", 50, 50),
            ("pm10", 100, 100),
            ("pm10", 175, 150),
            ("pm10", 250, 200),
            ("pm10", 350, 300),
            ("pm10", 430, 400),
            # NO2 (µg/m³, 24-hr)
            ("no2", 40, 50),
            ("no2", 80, 100),
            ("no2", 180, 200),
            ("no2", 280, 300),
            ("no2", 400, 400),
            # SO2 (µg/m³, 24-hr)
            ("so2", 40, 50),
            ("so2", 80, 100),
            ("so2", 380, 200),
            ("so2", 800, 300),
            ("so2", 1600, 400),
            # CO (mg/m³, 8-hr)
            ("co", 1.0, 50),
            ("co", 1.5, 75),
            ("co", 2.0, 100),
            ("co", 10.0, 200),
            ("co", 17.0, 300),
            ("co", 34.0, 400),
            # O3 (µg/m³, 8-hr)
            ("o3", 50, 50),
            ("o3", 100, 100),
            ("o3", 168, 200),
            ("o3", 208, 300),
            ("o3", 748, 400),
            # NH3 (µg/m³, 24-hr)
            ("nh3", 200, 50),
            ("nh3", 400, 100),
            ("nh3", 800, 200),
            # Pb (µg/m³, 24-hr)
            ("pb", 0.5, 50),
            ("pb", 1.0, 100),
            ("pb", 2.0, 200),
            ("pb", 3.5, 400),
        ],
    )
    def test_exact_cpcb_breakpoints(self, pollutant, value, expected):
        assert compute_sub_index(pollutant, value) == expected

    def test_severe_exceedance_capped_401_to_500(self):
        si_high = compute_sub_index("pm25", 300)
        si_extreme = compute_sub_index("pm25", 900)
        assert si_high is not None and 401 <= si_high <= 500
        assert si_extreme == 500

    def test_invalid_inputs_return_none(self):
        assert compute_sub_index("pm25", None) is None
        assert compute_sub_index("pm25", -5) is None
        assert compute_sub_index("pm25", float("nan")) is None
        assert compute_sub_index("pm25", float("inf")) is None
        assert compute_sub_index("pm25", 99999) is None
        assert compute_sub_index("unknown_gas", 20) is None

    def test_co_unit_conversion(self):
        assert convert_co_ug_to_mg(1000) == 1.0
        assert convert_co_ug_to_mg(1550) == 1.55
        assert convert_co_ug_to_mg(None) is None
        assert convert_co_ug_to_mg(-10) is None


class TestOverallCPCBAQI:
    def test_valid_calculation_and_dominant_pollutant(self):
        res = calculate_cpcb_aqi({
            "pm25": 90,   # SI = 200
            "pm10": 175,  # SI = 150
            "no2": 40,    # SI = 50
            "co": 1.0,    # SI = 50
        })
        assert res.is_valid is True
        assert res.aqi == 200
        assert res.category == "Moderate"
        assert res.dominant_pollutant == "pm25"
        assert res.dominant_pollutant_label == "PM2.5"
        assert res.valid_pollutant_count == 4

    def test_minimum_pollutant_rule_fewer_than_3(self):
        res = calculate_cpcb_aqi({"pm25": 75, "pm10": 120})
        assert res.is_valid is False
        assert res.aqi is None
        assert res.category == "AQI unavailable"
        assert "minimum 3" in (res.reason or "").lower()

    def test_minimum_pollutant_rule_missing_pm(self):
        res = calculate_cpcb_aqi({"no2": 50, "so2": 30, "o3": 60, "co": 1.2})
        assert res.is_valid is False
        assert res.aqi is None
        assert res.category == "AQI unavailable"
        assert "pm2.5" in (res.reason or "").lower()

    def test_missing_pollutants_never_treated_as_zero(self):
        res = calculate_cpcb_aqi({
            "pm25": 45,
            "pm10": None,
            "no2": 30,
            "so2": 20,
            "co": None,
        })
        assert res.is_valid is True
        assert "pm10" not in res.sub_indices
        assert "co" not in res.sub_indices
        assert res.valid_pollutant_count == 3

    def test_invalid_reading_ignored_with_warning(self):
        res = calculate_cpcb_aqi({
            "pm25": 60,
            "pm10": 100,
            "no2": -50,
            "so2": 40,
        })
        assert res.is_valid is True
        assert "no2" not in res.sub_indices
        assert len(res.warnings) >= 1

    @pytest.mark.parametrize(
        "aqi,expected_category",
        [
            (25, "Good"),
            (50, "Good"),
            (51, "Satisfactory"),
            (100, "Satisfactory"),
            (101, "Moderate"),
            (200, "Moderate"),
            (201, "Poor"),
            (300, "Poor"),
            (301, "Very Poor"),
            (400, "Very Poor"),
            (401, "Severe"),
            (500, "Severe"),
            (None, "AQI unavailable"),
        ],
    )
    def test_categories(self, aqi, expected_category):
        cat, color, impact = get_category_info(aqi)
        assert cat == expected_category
        assert color.startswith("#")
        assert len(impact) > 0
