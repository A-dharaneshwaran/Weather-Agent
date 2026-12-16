"""Tests for AirQualityService."""

from unittest.mock import MagicMock, patch

from src.services.air_quality_service import AirQualityService
from src.utils.weather_codes import us_aqi_category


def test_us_aqi_categories():
    assert us_aqi_category(25) == "Good"
    assert us_aqi_category(68) == "Moderate"
    assert us_aqi_category(120) == "Unhealthy for sensitive groups"
    assert us_aqi_category(175) == "Unhealthy"
    assert us_aqi_category(250) == "Very unhealthy"
    assert us_aqi_category(350) == "Hazardous"
    assert us_aqi_category(None) == "Unavailable"


def test_air_quality_parsing_and_missing_fallback():
    svc = AirQualityService()
    mock_resp = MagicMock()
    mock_resp.json.return_value = {
        "current": {"us_aqi": 68, "european_aqi": 30, "pm2_5": 15.5, "pm10": 17.7}
    }
    mock_resp.raise_for_status.return_value = None

    with patch("src.services.air_quality_service.requests.get", return_value=mock_resp):
        aq = svc.fetch_air_quality(11.0, 76.99, "Asia/Kolkata")

    assert aq["available"] is True
    assert aq["us_aqi"] == 68.0
    assert aq["us_aqi_category"] == "Moderate"
    assert aq["pm2_5"] == 15.5

    with patch("src.services.air_quality_service.requests.get", side_effect=RuntimeError("Network down")):
        aq_missing = svc.fetch_air_quality(11.0, 76.99, "Asia/Kolkata")

    assert aq_missing["available"] is False
    assert aq_missing["us_aqi_category"] == "Unavailable"
