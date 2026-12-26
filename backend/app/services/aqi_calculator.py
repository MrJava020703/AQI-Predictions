"""
Official CPCB (Central Pollution Control Board) India National Air Quality Index
(AQI) calculation engine.

Methodology reference:
  CPCB National Air Quality Index (2014), Ministry of Environment, Forest and
  Climate Change, Government of India.

Formula:
  Ip = [(IHI - ILO) / (BHI - BLO)] * (Cp - BLO) + ILO

Minimum data requirement (CPCB official rule):
  - At least 3 valid pollutant concentrations must be present.
  - At least one of those must be PM2.5 or PM10.
  - Missing/invalid/negative values are NEVER assumed to be zero.

Averaging periods & units:
  - PM2.5, PM10, NO2, SO2, NH3, Pb: 24-hour average, µg/m³
  - CO: 8-hour average, mg/m³ (note: APIs returning µg/m³ must divide by 1000)
  - O3: 8-hour average, µg/m³
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

STANDARD_NAME = "CPCB India National AQI"

# Continuous CPCB breakpoint knots matching the official CPCB published table:
# (BLO, BHI, ILO, IHI) for bands:
#   Good (0-50), Satisfactory (51-100), Moderate (101-200),
#   Poor (201-300), Very Poor (301-400)
# Concentrations strictly above the last BHI enter Severe (401-500).
CPCB_BREAKPOINTS: Dict[str, List[Tuple[float, float, int, int]]] = {
    "pm25": [
        (0.0, 30.0, 0, 50),
        (30.0, 60.0, 50, 100),
        (60.0, 90.0, 100, 200),
        (90.0, 120.0, 200, 300),
        (120.0, 250.0, 300, 400),
    ],
    "pm10": [
        (0.0, 50.0, 0, 50),
        (50.0, 100.0, 50, 100),
        (100.0, 250.0, 100, 200),
        (250.0, 350.0, 200, 300),
        (350.0, 430.0, 300, 400),
    ],
    "no2": [
        (0.0, 40.0, 0, 50),
        (40.0, 80.0, 50, 100),
        (80.0, 180.0, 100, 200),
        (180.0, 280.0, 200, 300),
        (280.0, 400.0, 300, 400),
    ],
    "so2": [
        (0.0, 40.0, 0, 50),
        (40.0, 80.0, 50, 100),
        (80.0, 380.0, 100, 200),
        (380.0, 800.0, 200, 300),
        (800.0, 1600.0, 300, 400),
    ],
    "co": [
        (0.0, 1.0, 0, 50),
        (1.0, 2.0, 50, 100),
        (2.0, 10.0, 100, 200),
        (10.0, 17.0, 200, 300),
        (17.0, 34.0, 300, 400),
    ],
    "o3": [
        (0.0, 50.0, 0, 50),
        (50.0, 100.0, 50, 100),
        (100.0, 168.0, 100, 200),
        (168.0, 208.0, 200, 300),
        (208.0, 748.0, 300, 400),
    ],
    "nh3": [
        (0.0, 200.0, 0, 50),
        (200.0, 400.0, 50, 100),
        (400.0, 800.0, 100, 200),
        (800.0, 1200.0, 200, 300),
        (1200.0, 1800.0, 300, 400),
    ],
    "pb": [
        (0.0, 0.5, 0, 50),
        (0.5, 1.0, 50, 100),
        (1.0, 2.0, 100, 200),
        (2.0, 3.0, 200, 300),
        (3.0, 3.5, 300, 400),
    ],
}

# Official CPCB pollutant metadata
POLLUTANT_META: Dict[str, Dict[str, str]] = {
    "pm25": {"label": "PM2.5", "full_name": "Fine Particulate Matter", "unit": "µg/m³", "averaging_period": "24-hr"},
    "pm10": {"label": "PM10", "full_name": "Coarse Particulate Matter", "unit": "µg/m³", "averaging_period": "24-hr"},
    "no2": {"label": "NO₂", "full_name": "Nitrogen Dioxide", "unit": "µg/m³", "averaging_period": "24-hr"},
    "so2": {"label": "SO₂", "full_name": "Sulphur Dioxide", "unit": "µg/m³", "averaging_period": "24-hr"},
    "co": {"label": "CO", "full_name": "Carbon Monoxide", "unit": "mg/m³", "averaging_period": "8-hr"},
    "o3": {"label": "O₃", "full_name": "Ozone", "unit": "µg/m³", "averaging_period": "8-hr"},
    "nh3": {"label": "NH₃", "full_name": "Ammonia", "unit": "µg/m³", "averaging_period": "24-hr"},
    "pb": {"label": "Pb", "full_name": "Lead", "unit": "µg/m³", "averaging_period": "24-hr"},
}

AQI_CATEGORIES = [
    (0, 50, "Good", "#16A34A", "Minimal impact"),
    (51, 100, "Satisfactory", "#84CC16", "Minor breathing discomfort to sensitive people"),
    (101, 200, "Moderate", "#EAB308", "Breathing discomfort to people with lung, asthma, and heart conditions"),
    (201, 300, "Poor", "#F97316", "Breathing discomfort to most people on prolonged exposure"),
    (301, 400, "Very Poor", "#DC2626", "Respiratory illness on prolonged exposure"),
    (401, 500, "Severe", "#7F1D1D", "Serious respiratory effects even on healthy people"),
]

# Physical upper sanity guards to reject corrupted sensor readings (still allows extreme pollution events)
MAX_PLAUSIBLE_CONCENTRATION: Dict[str, float] = {
    "pm25": 2500.0,
    "pm10": 4000.0,
    "no2": 3000.0,
    "so2": 5000.0,
    "co": 150.0,
    "o3": 2000.0,
    "nh3": 5000.0,
    "pb": 50.0,
}

# Normalization aliases for input keys
KEY_ALIASES: Dict[str, str] = {
    "pm2_5": "pm25",
    "pm2.5": "pm25",
    "pm25": "pm25",
    "pm10": "pm10",
    "no2": "no2",
    "nitrogen_dioxide": "no2",
    "so2": "so2",
    "sulphur_dioxide": "so2",
    "sulfur_dioxide": "so2",
    "co": "co",
    "carbon_monoxide": "co",
    "o3": "o3",
    "ozone": "o3",
    "nh3": "nh3",
    "ammonia": "nh3",
    "pb": "pb",
    "lead": "pb",
}


@dataclass
class AQICalculationResult:
    aqi: Optional[int]
    category: str
    color: str
    health_impact: str
    dominant_pollutant: Optional[str]
    dominant_pollutant_label: Optional[str]
    sub_indices: Dict[str, int]
    valid_pollutant_count: int
    is_valid: bool
    standard: str = STANDARD_NAME
    reason: Optional[str] = None
    warnings: List[str] = field(default_factory=list)


def normalize_pollutant_key(key: str) -> Optional[str]:
    return KEY_ALIASES.get(key.strip().lower())


def is_valid_concentration(pollutant: str, value: Optional[float]) -> bool:
    if value is None or isinstance(value, bool):
        return False
    try:
        v = float(value)
    except (TypeError, ValueError):
        return False
    if not math.isfinite(v) or v < 0:
        return False
    upper = MAX_PLAUSIBLE_CONCENTRATION.get(pollutant)
    if upper is not None and v > upper:
        return False
    return True


def convert_co_ug_to_mg(value_ug_per_m3: Optional[float]) -> Optional[float]:
    """Convert CO from µg/m³ (e.g. Open-Meteo / OpenWeather) to mg/m³ (CPCB standard)."""
    if value_ug_per_m3 is None:
        return None
    try:
        v = float(value_ug_per_m3)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(v) or v < 0:
        return None
    return round(v / 1000.0, 4)


def compute_sub_index(pollutant: str, concentration: Optional[float]) -> Optional[int]:
    """
    Calculate the CPCB sub-index for a single pollutant.
    Returns None if pollutant is unsupported or concentration is invalid/missing.
    """
    code = normalize_pollutant_key(pollutant)
    if code is None or code not in CPCB_BREAKPOINTS:
        return None
    if not is_valid_concentration(code, concentration):
        return None

    cp = float(concentration)  # type: ignore[arg-type]
    bands = CPCB_BREAKPOINTS[code]

    for blo, bhi, ilo, ihi in bands:
        if blo <= cp <= bhi:
            sub = ((ihi - ilo) / (bhi - blo)) * (cp - blo) + ilo
            return int(round(sub))

    # Concentration exceeds the Very Poor upper bound (CPCB Severe category: 401–500).
    # CPCB defines the Severe band as open-ended (> B_last) and caps AQI at 500.
    # For monotonic reporting within 401–500, extend linearly using the prior band's slope.
    prev_lo, prev_hi, _, _ = bands[-2]
    _, last_hi, _, last_ihi = bands[-1]
    span = max(last_hi - prev_lo, 1e-6)
    # Match CPCB Excel reference behavior where PM2.5 > 250 spans 250->380 => 400->500
    step = last_hi - prev_hi if (last_hi - prev_hi) > 0 else span
    extrapolated = last_ihi + (cp - last_hi) * (100.0 / step)
    return int(max(401, min(500, round(extrapolated))))


def get_category_info(aqi: Optional[int]) -> Tuple[str, str, str]:
    """Return (category, hex_color, health_impact) for a CPCB AQI value."""
    if aqi is None:
        return ("AQI unavailable", "#64748B", "Insufficient valid pollutant readings to calculate CPCB AQI.")
    val = max(0, min(500, int(round(aqi))))
    for low, high, label, color, impact in AQI_CATEGORIES:
        if low <= val <= high:
            return (label, color, impact)
    return ("Severe", "#7F1D1D", "Serious respiratory effects even on healthy people")


def category(aqi: Optional[int]) -> str:
    return get_category_info(aqi)[0]


def calculate_cpcb_aqi(
    pollutants: Dict[str, Optional[float]],
    enforce_minimum_pollutants: bool = True,
) -> AQICalculationResult:
    """
    Calculate overall Indian CPCB National AQI from pollutant concentrations.

    Expects:
      - PM2.5, PM10, NO2, SO2, O3, NH3, Pb in µg/m³
      - CO in mg/m³
    """
    normalized: Dict[str, Optional[float]] = {}
    warnings: List[str] = []

    for raw_key, value in pollutants.items():
        code = normalize_pollutant_key(raw_key)
        if code is None:
            continue
        if value is not None:
            if not is_valid_concentration(code, value):
                warnings.append(f"Ignored invalid/out-of-range reading for {POLLUTANT_META[code]['label']}: {value}")
                normalized[code] = None
            else:
                normalized[code] = float(value)
        else:
            normalized[code] = None

    sub_indices: Dict[str, int] = {}
    for code, conc in normalized.items():
        if conc is None:
            continue
        si = compute_sub_index(code, conc)
        if si is not None:
            sub_indices[code] = si
            last_hi = CPCB_BREAKPOINTS[code][-1][1]
            if conc > last_hi:
                warnings.append(
                    f"{POLLUTANT_META[code]['label']} ({conc} {POLLUTANT_META[code]['unit']}) exceeds CPCB Severe threshold (>{last_hi}); capped at AQI 500 scale."
                )

    valid_count = len(sub_indices)
    has_pm = ("pm25" in sub_indices) or ("pm10" in sub_indices)

    if enforce_minimum_pollutants and (valid_count < 3 or not has_pm):
        reasons = []
        if valid_count < 3:
            reasons.append(f"only {valid_count} valid pollutant(s) available (minimum 3 required)")
        if not has_pm:
            reasons.append("neither PM2.5 nor PM10 is available")
        return AQICalculationResult(
            aqi=None,
            category="AQI unavailable",
            color="#64748B",
            health_impact="Insufficient valid pollutant readings to calculate CPCB AQI.",
            dominant_pollutant=None,
            dominant_pollutant_label=None,
            sub_indices=sub_indices,
            valid_pollutant_count=valid_count,
            is_valid=False,
            reason="CPCB minimum requirement not met: " + "; ".join(reasons) + ".",
            warnings=warnings,
        )

    if valid_count == 0:
        return AQICalculationResult(
            aqi=None,
            category="AQI unavailable",
            color="#64748B",
            health_impact="No valid pollutant readings available.",
            dominant_pollutant=None,
            dominant_pollutant_label=None,
            sub_indices={},
            valid_pollutant_count=0,
            is_valid=False,
            reason="No valid pollutant readings provided.",
            warnings=warnings,
        )

    dominant = max(sub_indices, key=lambda k: sub_indices[k])
    overall_aqi = max(0, min(500, sub_indices[dominant]))
    cat_label, color, impact = get_category_info(overall_aqi)

    return AQICalculationResult(
        aqi=overall_aqi,
        category=cat_label,
        color=color,
        health_impact=impact,
        dominant_pollutant=dominant,
        dominant_pollutant_label=POLLUTANT_META[dominant]["label"],
        sub_indices=sub_indices,
        valid_pollutant_count=valid_count,
        is_valid=True,
        warnings=warnings,
    )


def calculate_aqi(pollutants: Dict[str, Optional[float]]) -> Tuple[Optional[int], Optional[str], Dict[str, int]]:
    """Backward-compatible helper returning (aqi, dominant_pollutant, sub_indices)."""
    result = calculate_cpcb_aqi(pollutants)
    return result.aqi, result.dominant_pollutant, result.sub_indices
