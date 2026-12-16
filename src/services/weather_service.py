"""Open-Meteo Current, Daily, and Hourly Weather Forecast Service."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
from zoneinfo import ZoneInfo
import requests

from src.config import AppConfig
from src.utils.weather_codes import degrees_to_compass, describe_wmo_code


def _round1(val: Any) -> Optional[float]:
    if val is None:
        return None
    return round(float(val), 1)


def _meters_to_km(val: Any) -> Optional[float]:
    if val is None:
        return None
    return round(float(val) / 1000.0, 1)


class WeatherService:
    """Fetches and normalizes weather data from Open-Meteo Forecast API."""

    def __init__(self, config: Optional[AppConfig] = None) -> None:
        self.config = config or AppConfig()

    def fetch_weather(
        self,
        latitude: float,
        longitude: float,
        timezone_name: str,
        now_override: Optional[datetime] = None,
    ) -> dict[str, Any]:
        """Fetch current, daily, and rolling 12-hour forecast from Open-Meteo."""
        params = {
            "latitude": latitude,
            "longitude": longitude,
            "timezone": timezone_name,
            "forecast_days": 2,
            "current": ",".join(
                [
                    "temperature_2m",
                    "relative_humidity_2m",
                    "apparent_temperature",
                    "precipitation",
                    "rain",
                    "showers",
                    "weather_code",
                    "cloud_cover",
                    "surface_pressure",
                    "wind_speed_10m",
                    "wind_direction_10m",
                    "wind_gusts_10m",
                    "visibility",
                ]
            ),
            "hourly": ",".join(
                [
                    "temperature_2m",
                    "apparent_temperature",
                    "precipitation_probability",
                    "precipitation",
                    "rain",
                    "showers",
                    "weather_code",
                    "wind_speed_10m",
                    "wind_direction_10m",
                    "wind_gusts_10m",
                    "visibility",
                    "relative_humidity_2m",
                    "uv_index",
                ]
            ),
            "daily": ",".join(
                [
                    "weather_code",
                    "temperature_2m_max",
                    "temperature_2m_min",
                    "sunrise",
                    "sunset",
                    "precipitation_sum",
                    "precipitation_probability_max",
                    "wind_speed_10m_max",
                    "wind_gusts_10m_max",
                    "uv_index_max",
                ]
            ),
        }

        resp = requests.get(
            self.config.open_meteo_forecast_url,
            params=params,
            timeout=self.config.request_timeout,
        )
        resp.raise_for_status()
        raw = resp.json()

        tz = ZoneInfo(timezone_name)
        local_now = now_override.astimezone(tz) if now_override else datetime.now(tz)

        current = self._parse_current(raw.get("current", {}))
        daily = self._parse_daily(raw.get("daily", {}))
        hourly_12 = self._parse_rolling_12_hours(raw.get("hourly", {}), local_now, tz)

        return {
            "timezone": timezone_name,
            "observed_at": current.get("time") or local_now.strftime("%Y-%m-%d %H:%M"),
            "current": current,
            "daily": daily,
            "hourly_next_12": hourly_12,
        }

    def _parse_current(self, cur: dict[str, Any]) -> dict[str, Any]:
        code = cur.get("weather_code")
        wind_deg = cur.get("wind_direction_10m")
        raw_time = cur.get("time")
        formatted_time = raw_time.replace("T", " ") if isinstance(raw_time, str) else None
        return {
            "time": formatted_time,
            "temperature_c": _round1(cur.get("temperature_2m")),
            "apparent_temperature_c": _round1(cur.get("apparent_temperature")),
            "humidity_pct": _round1(cur.get("relative_humidity_2m")),
            "precipitation_mm": _round1(cur.get("precipitation")),
            "rain_mm": _round1(cur.get("rain")),
            "showers_mm": _round1(cur.get("showers")),
            "weather_code": code,
            "condition": describe_wmo_code(code),
            "cloud_cover_pct": _round1(cur.get("cloud_cover")),
            "wind_speed_kmh": _round1(cur.get("wind_speed_10m")),
            "wind_direction_deg": _round1(wind_deg),
            "wind_direction_compass": degrees_to_compass(wind_deg),
            "wind_gusts_kmh": _round1(cur.get("wind_gusts_10m")),
            "surface_pressure_hpa": _round1(cur.get("surface_pressure")),
            "visibility_km": _meters_to_km(cur.get("visibility")),
        }

    def _parse_daily(self, daily: dict[str, Any]) -> dict[str, Any]:
        def _first(key: str) -> Any:
            arr = daily.get(key)
            return arr[0] if isinstance(arr, list) and arr else None

        code = _first("weather_code")
        sunrise_raw = _first("sunrise")
        sunset_raw = _first("sunset")
        sunrise = sunrise_raw.split("T")[-1] if isinstance(sunrise_raw, str) and "T" in sunrise_raw else sunrise_raw
        sunset = sunset_raw.split("T")[-1] if isinstance(sunset_raw, str) and "T" in sunset_raw else sunset_raw

        return {
            "weather_code": code,
            "dominant_condition": describe_wmo_code(code),
            "temp_max_c": _round1(_first("temperature_2m_max")),
            "temp_min_c": _round1(_first("temperature_2m_min")),
            "sunrise": sunrise or "Unavailable",
            "sunset": sunset or "Unavailable",
            "precipitation_sum_mm": _round1(_first("precipitation_sum")),
            "precipitation_probability_max_pct": _round1(
                _first("precipitation_probability_max")
            ),
            "wind_speed_max_kmh": _round1(_first("wind_speed_10m_max")),
            "wind_gusts_max_kmh": _round1(_first("wind_gusts_10m_max")),
            "uv_index_max": _round1(_first("uv_index_max")),
        }

    def _parse_rolling_12_hours(
        self, hourly: dict[str, Any], local_now: datetime, tz: ZoneInfo
    ) -> list[dict[str, Any]]:
        times: list[str] = hourly.get("time") or []
        if not times:
            return []

        # Floor current local time to the hour, or select next applicable interval
        # If local_now is 13:15, next applicable forecast hour is 14:00 (or >= 13:00 if exact)
        # We select entries whose timestamp >= local_now (so if 13:15, starts at 14:00; if 13:00, starts at 13:00).
        start_idx = None
        for idx, t_str in enumerate(times):
            dt = datetime.fromisoformat(t_str).replace(tzinfo=tz)
            if dt >= local_now:
                start_idx = idx
                break

        if start_idx is None:
            return []

        selected = []
        end_idx = min(start_idx + 12, len(times))

        def _get(key: str, i: int) -> Any:
            arr = hourly.get(key)
            if isinstance(arr, list) and i < len(arr):
                return arr[i]
            return None

        for i in range(start_idx, end_idx):
            t_str = times[i]
            dt = datetime.fromisoformat(t_str).replace(tzinfo=tz)
            code = _get("weather_code", i)
            wind_deg = _get("wind_direction_10m", i)
            selected.append(
                {
                    "time_iso": t_str,
                    "time_label": dt.strftime("%H:%M"),
                    "date_label": dt.strftime("%Y-%m-%d"),
                    "weather_code": code,
                    "condition": describe_wmo_code(code),
                    "temperature_c": _round1(_get("temperature_2m", i)),
                    "apparent_temperature_c": _round1(_get("apparent_temperature", i)),
                    "precipitation_probability_pct": _round1(
                        _get("precipitation_probability", i)
                    ),
                    "precipitation_mm": _round1(_get("precipitation", i)),
                    "rain_mm": _round1(_get("rain", i)),
                    "showers_mm": _round1(_get("showers", i)),
                    "wind_speed_kmh": _round1(_get("wind_speed_10m", i)),
                    "wind_direction_compass": degrees_to_compass(wind_deg),
                    "wind_gusts_kmh": _round1(_get("wind_gusts_10m", i)),
                    "visibility_km": _meters_to_km(_get("visibility", i)),
                    "humidity_pct": _round1(_get("relative_humidity_2m", i)),
                    "uv_index": _round1(_get("uv_index", i)),
                }
            )
        return selected
