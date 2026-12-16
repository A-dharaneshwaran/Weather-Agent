"""Open-Meteo Air Quality Service."""

from __future__ import annotations

from typing import Any, Optional
import requests

from src.config import AppConfig
from src.utils.weather_codes import us_aqi_category


def _round1(val: Any) -> Optional[float]:
    if val is None:
        return None
    return round(float(val), 1)


class AirQualityService:
    """Fetches and normalizes air-quality data from Open-Meteo Air Quality API."""

    def __init__(self, config: Optional[AppConfig] = None) -> None:
        self.config = config or AppConfig()

    def fetch_air_quality(
        self, latitude: float, longitude: float, timezone_name: str
    ) -> dict[str, Any]:
        """Fetch current and hourly air quality metrics. Never fabricates missing data."""
        params = {
            "latitude": latitude,
            "longitude": longitude,
            "timezone": timezone_name,
            "current": ",".join(
                [
                    "us_aqi",
                    "european_aqi",
                    "pm2_5",
                    "pm10",
                    "carbon_monoxide",
                    "nitrogen_dioxide",
                    "ozone",
                    "sulphur_dioxide",
                ]
            ),
            "hourly": "us_aqi,pm2_5,pm10",
        }

        try:
            resp = requests.get(
                self.config.open_meteo_air_quality_url,
                params=params,
                timeout=self.config.request_timeout,
            )
            resp.raise_for_status()
            raw = resp.json()
        except Exception:
            return self._unavailable_payload()

        cur = raw.get("current") or {}
        if not cur:
            return self._unavailable_payload()

        us_aqi = _round1(cur.get("us_aqi"))
        return {
            "available": us_aqi is not None or cur.get("pm2_5") is not None,
            "us_aqi": us_aqi,
            "us_aqi_category": us_aqi_category(us_aqi),
            "european_aqi": _round1(cur.get("european_aqi")),
            "pm2_5": _round1(cur.get("pm2_5")),
            "pm10": _round1(cur.get("pm10")),
            "carbon_monoxide": _round1(cur.get("carbon_monoxide")),
            "nitrogen_dioxide": _round1(cur.get("nitrogen_dioxide")),
            "ozone": _round1(cur.get("ozone")),
            "sulphur_dioxide": _round1(cur.get("sulphur_dioxide")),
        }

    @staticmethod
    def _unavailable_payload() -> dict[str, Any]:
        return {
            "available": False,
            "us_aqi": None,
            "us_aqi_category": "Unavailable",
            "european_aqi": None,
            "pm2_5": None,
            "pm10": None,
            "carbon_monoxide": None,
            "nitrogen_dioxide": None,
            "ozone": None,
            "sulphur_dioxide": None,
        }
