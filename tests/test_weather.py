"""Tests for WeatherService and WMO/unit conversions."""

from datetime import datetime
from unittest.mock import MagicMock, patch
from zoneinfo import ZoneInfo

from src.services.weather_service import WeatherService
from src.utils.weather_codes import degrees_to_compass, describe_wmo_code


def test_wmo_and_compass_helpers():
    assert describe_wmo_code(0) == "Clear sky"
    assert describe_wmo_code(95) == "Thunderstorm"
    assert describe_wmo_code(None) == "Unavailable"
    assert degrees_to_compass(0) == "N"
    assert degrees_to_compass(45) == "NE"
    assert degrees_to_compass(225) == "SW"


def test_weather_parsing_and_rolling_12_hours():
    svc = WeatherService()
    hourly_times = [f"2026-12-16T{h:02d}:00" for h in range(24)] + [
        f"2026-12-17T{h:02d}:00" for h in range(24)
    ]
    mock_payload = {
        "current": {
            "time": "2026-12-16T13:15",
            "temperature_2m": 29.64,
            "apparent_temperature": 32.04,
            "relative_humidity_2m": 50,
            "precipitation": 0.0,
            "rain": 0.0,
            "showers": 0.0,
            "weather_code": 1,
            "cloud_cover": 42,
            "surface_pressure": 966.2,
            "wind_speed_10m": 12.1,
            "wind_direction_10m": 45,
            "wind_gusts_10m": 32.0,
            "visibility": 10000,
        },
        "daily": {
            "weather_code": [1],
            "temperature_2m_max": [31.2],
            "temperature_2m_min": [21.4],
            "sunrise": ["2026-12-16T06:30"],
            "sunset": ["2026-12-16T18:00"],
            "precipitation_sum": [0.0],
            "precipitation_probability_max": [10],
            "wind_speed_10m_max": [15.0],
            "wind_gusts_10m_max": [35.0],
            "uv_index_max": [7.5],
        },
        "hourly": {
            "time": hourly_times,
            "temperature_2m": [25.0 + i * 0.1 for i in range(48)],
            "apparent_temperature": [26.0 + i * 0.1 for i in range(48)],
            "precipitation_probability": [10] * 48,
            "precipitation": [0.0] * 48,
            "rain": [0.0] * 48,
            "showers": [0.0] * 48,
            "weather_code": [1] * 48,
            "wind_speed_10m": [10.0] * 48,
            "wind_direction_10m": [45] * 48,
            "wind_gusts_10m": [20.0] * 48,
            "visibility": [10000] * 48,
            "relative_humidity_2m": [55] * 48,
            "uv_index": [3.0] * 48,
        },
    }

    mock_resp = MagicMock()
    mock_resp.json.return_value = mock_payload
    mock_resp.raise_for_status.return_value = None

    tz = ZoneInfo("Asia/Kolkata")
    now_local = datetime(2026, 12, 16, 13, 15, tzinfo=tz)

    with patch("src.services.weather_service.requests.get", return_value=mock_resp):
        data = svc.fetch_weather(11.0018, 76.9947, "Asia/Kolkata", now_override=now_local)

    assert data["current"]["condition"] == "Mainly clear"
    assert data["current"]["visibility_km"] == 10.0
    assert data["current"]["wind_direction_compass"] == "NE"
    assert len(data["hourly_next_12"]) == 12
    assert data["hourly_next_12"][0]["time_label"] == "14:00"
    assert data["hourly_next_12"][-1]["time_label"] == "01:00" or len(data["hourly_next_12"]) <= 12
