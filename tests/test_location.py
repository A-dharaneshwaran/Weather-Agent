"""Tests for LocationService."""

from unittest.mock import MagicMock, patch
import pytest

from src.services.location_service import LocationService


def test_geocoding_multiple_matches():
    svc = LocationService()
    mock_resp = MagicMock()
    mock_resp.json.return_value = {
        "results": [
            {
                "name": "Coimbatore",
                "latitude": 11.0055,
                "longitude": 76.9661,
                "timezone": "Asia/Kolkata",
                "country": "India",
                "admin1": "Tamil Nadu",
            },
            {
                "name": "Coimbatore North",
                "latitude": 11.05,
                "longitude": 76.95,
                "timezone": "Asia/Kolkata",
                "country": "India",
                "admin1": "Tamil Nadu",
            },
        ]
    }
    mock_resp.raise_for_status.return_value = None

    with patch("src.services.location_service.requests.get", return_value=mock_resp):
        results = svc.search_by_name("Coimbatore")

    assert len(results) == 2
    assert results[0].name == "Coimbatore"
    assert results[0].timezone == "Asia/Kolkata"


def test_manual_coordinates_preserved_and_timezone_resolved():
    svc = LocationService()
    loc = svc.from_manual_coordinates(11.0018, 76.9947, label="Custom Spot")
    assert loc.latitude == 11.0018
    assert loc.longitude == 76.9947
    assert loc.timezone == "Asia/Kolkata"
    assert loc.source == "manual"


def test_invalid_coordinates_raise():
    svc = LocationService()
    with pytest.raises(ValueError):
        svc.from_manual_coordinates(95.0, 76.99)
    with pytest.raises(ValueError):
        svc.from_manual_coordinates(11.0, 185.0)
