"""Tests for AIService and RecommendationEngine."""

import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import pytest

from src.config import AppConfig
from src.services.ai_service import AIService, validate_ai_response
from src.services.recommendation_service import RecommendationEngine


def test_recommendation_engine_windows():
    engine = RecommendationEngine()
    hourly = [
        {"time_label": "14:00", "weather_code": 1, "temperature_c": 28.0, "apparent_temperature_c": 29.0, "precipitation_probability_pct": 10, "precipitation_mm": 0.0, "wind_speed_kmh": 12.0, "wind_gusts_kmh": 20.0, "uv_index": 5.0, "visibility_km": 10.0},
        {"time_label": "15:00", "weather_code": 95, "temperature_c": 27.0, "apparent_temperature_c": 28.0, "precipitation_probability_pct": 90, "precipitation_mm": 5.0, "wind_speed_kmh": 40.0, "wind_gusts_kmh": 60.0, "uv_index": 2.0, "visibility_km": 2.0},
        {"time_label": "16:00", "weather_code": 1, "temperature_c": 26.0, "apparent_temperature_c": 27.0, "precipitation_probability_pct": 10, "precipitation_mm": 0.0, "wind_speed_kmh": 10.0, "wind_gusts_kmh": 15.0, "uv_index": 3.0, "visibility_km": 10.0},
    ]
    res = engine.recommend_best_windows(hourly, activity="walking", air_quality={"us_aqi": 50})
    assert len(res["windows"]) == 2
    assert res["windows"][0]["start"] == "14:00"
    assert res["windows"][1]["start"] == "16:00"


def test_recommendation_engine_poor_aqi_blocks():
    engine = RecommendationEngine()
    res = engine.recommend_best_windows([{"time_label": "14:00"}], activity="exercise", air_quality={"us_aqi": 180})
    assert res["windows"] == []
    assert "poor air quality" in res["summary"].lower()


def test_ai_service_validation_and_retry():
    cfg = AppConfig(groq_api_key="gsk_test_key_12345")
    svc = AIService(cfg)

    valid_json = {
        "weather_summary": "Clear and warm.",
        "outdoor_suitability": {"rating": "Good", "explanation": "Mild winds."},
        "travel_guidance": {
            "summary": "Favorable.",
            "umbrella": "Not needed.",
            "car": "Normal visibility.",
            "bike": "Wear sunglasses.",
            "recommended_mode": "Any",
            "clothing": "Light cotton.",
            "health": "Stay hydrated.",
            "best_time_to_go_out": "14:00",
        },
        "precautions": ["Stay hydrated"],
        "additional_notes": ["Automated note"],
    }

    bad_resp = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="not json"))])
    good_resp = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(valid_json)))])

    mock_client = MagicMock()
    mock_client.chat.completions.create.side_effect = [bad_resp, good_resp]

    with patch.object(svc, "_get_client", return_value=mock_client):
        result = svc.generate_briefing("Coimbatore", {}, {}, {}, max_retries=1)

    assert result["outdoor_suitability"]["rating"] == "Good"
    with pytest.raises(ValueError):
        validate_ai_response({"weather_summary": "incomplete"})
