"""Health recommendations aligned with CPCB India National AQI categories."""

from typing import Dict, List, Optional
from app.services.aqi_calculator import get_category_info

RECOMMENDATIONS_BY_CATEGORY: Dict[str, Dict[str, object]] = {
    "Good": {
        "summary": "Normal outdoor activities are generally suitable for everyone.",
        "actions": [
            "Enjoy regular outdoor exercise, walking, and sports.",
            "Keep indoor spaces naturally ventilated when comfortable.",
            "Continue monitoring air quality changes throughout the day.",
        ],
        "groups": {
            "general": "Air quality poses minimal risk. Normal outdoor activities are suitable.",
            "children": "Safe for outdoor play, school sports, and physical education.",
            "elderly": "Suitable for regular morning/evening walks and outdoor routines.",
            "asthma": "Low risk of irritation; keep standard reliever medication on hand as usual.",
            "heart": "Normal activity levels are generally safe; follow routine medical advice.",
        },
    },
    "Satisfactory": {
        "summary": "Sensitive individuals should remain aware of mild respiratory symptoms.",
        "actions": [
            "Most people can continue outdoor activities normally.",
            "Unusually sensitive people should monitor for coughing or eye irritation.",
            "Consider lower-intensity exercise near heavy traffic corridors.",
        ],
        "groups": {
            "general": "Acceptable air quality for normal outdoor routines.",
            "children": "Safe for outdoor play; take breaks if sensitive children show discomfort.",
            "elderly": "Generally safe, though sensitive individuals should avoid high-traffic zones.",
            "asthma": "Monitor symptoms during vigorous outdoor exertion; keep inhaler accessible.",
            "heart": "Watch for unusual fatigue or breathlessness during prolonged exertion.",
        },
    },
    "Moderate": {
        "summary": "People with respiratory or cardiac conditions should limit prolonged outdoor exertion.",
        "actions": [
            "Reduce prolonged or heavy outdoor workouts, especially near main roads.",
            "Keep windows partially closed during peak rush-hour pollution spikes.",
            "Sensitive groups may consider a well-fitted mask outdoors during high dust.",
        ],
        "groups": {
            "general": "Acceptable for brief activities; limit prolonged heavy exertion outdoors.",
            "children": "Encourage lighter play and indoor breaks during peak pollution hours.",
            "elderly": "Prefer shorter walks in green areas rather than busy roadways.",
            "asthma": "Limit prolonged outdoor exertion and watch closely for wheezing or coughing.",
            "heart": "Reduce strenuous outdoor activity and monitor for chest discomfort or fatigue.",
        },
    },
    "Poor": {
        "summary": "Reduce prolonged outdoor activities; sensitive groups should stay indoors more often.",
        "actions": [
            "Move vigorous workouts indoors where air is cleaner.",
            "Close windows and run HEPA air purification indoors if available.",
            "Wear a properly fitted N95/KN95 mask when commuting outdoors.",
        ],
        "groups": {
            "general": "Reduce prolonged outdoor exertion; take frequent indoor breaks.",
            "children": "Limit extended outdoor sports and keep school breaks shorter outdoors.",
            "elderly": "Avoid prolonged outdoor exposure, especially early morning and late night.",
            "asthma": "Avoid prolonged outdoor activity; follow your action plan if symptoms appear.",
            "heart": "Avoid strenuous activity outdoors and contact a clinician if symptoms worsen.",
        },
    },
    "Very Poor": {
        "summary": "Avoid prolonged outdoor exertion and follow official public health advisories.",
        "actions": [
            "Stay indoors as much as possible with doors and windows sealed.",
            "Run indoor air purifiers on medium-high if available; avoid indoor smoke/incense.",
            "Use a well-fitted N95/FFP2 respirator if essential outdoor travel is unavoidable.",
        ],
        "groups": {
            "general": "Avoid prolonged outdoor exertion; shift physical activity indoors.",
            "children": "Keep children indoors for play and sports until air quality improves.",
            "elderly": "Remain indoors in filtered spaces and avoid unnecessary outdoor trips.",
            "asthma": "Stay indoors, keep medications ready, and seek medical advice for flare-ups.",
            "heart": "Avoid outdoor exertion completely and monitor blood pressure/symptoms closely.",
        },
    },
    "Severe": {
        "summary": "Avoid outdoor physical activity, particularly for vulnerable individuals.",
        "actions": [
            "Cancel non-essential outdoor travel and outdoor exercise immediately.",
            "Seal window gaps, use HEPA air filtration indoors, and avoid burning candles or incense.",
            "Follow local pollution-control advisories and wear an N95/FFP2 mask if you must go outside.",
        ],
        "groups": {
            "general": "Avoid all outdoor physical exertion; remain indoors whenever possible.",
            "children": "Keep children indoors completely; schools may follow local health guidance.",
            "elderly": "Stay strictly indoors in clean, filtered air and monitor health closely.",
            "asthma": "High risk of severe respiratory symptoms; stay indoors and follow medical guidance.",
            "heart": "Serious risk on exposure; remain indoors and seek prompt care if unwell.",
        },
    },
}

DEFAULT_UNAVAILABLE = {
    "summary": "Air quality data is currently insufficient to determine an official CPCB AQI category.",
    "actions": [
        "Wait for the next valid sensor update before planning intense outdoor exertion.",
        "Check local official CPCB bulletins if visible haze or smoke is present.",
    ],
    "groups": {
        "general": "Insufficient measurements available to provide category-specific guidance.",
        "children": "Follow local visual conditions and official advisories.",
        "elderly": "Exercise caution if visible haze, smoke, or dust is present.",
        "asthma": "Keep rescue medication handy and follow personal symptom cues.",
        "heart": "Avoid unnecessary exertion if air appears visibly polluted.",
    },
}


def get_health_recommendations(aqi: Optional[int]) -> Dict[str, object]:
    cat_label, color, impact = get_category_info(aqi)
    rec = RECOMMENDATIONS_BY_CATEGORY.get(cat_label, DEFAULT_UNAVAILABLE)
    return {
        "aqi": aqi,
        "category": cat_label,
        "color": color,
        "health_impact": impact,
        "summary": rec["summary"],
        "actions": rec["actions"],
        "groups": rec["groups"],
        "disclaimer": "These are general informational recommendations aligned with CPCB AQI categories, not medical diagnoses.",
    }
