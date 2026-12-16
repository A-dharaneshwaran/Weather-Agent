"""WMO Weather interpretation codes, compass directions, and AQI categories."""

from __future__ import annotations

from typing import Optional

WMO_WEATHER_CODES: dict[int, str] = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Light freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snow fall",
    73: "Moderate snow fall",
    75: "Heavy snow fall",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}

COMPASS_DIRECTIONS = [
    "N",
    "NNE",
    "NE",
    "ENE",
    "E",
    "ESE",
    "SE",
    "SSE",
    "S",
    "SSW",
    "SW",
    "WSW",
    "W",
    "WNW",
    "NW",
    "NNW",
]


def describe_wmo_code(code: Optional[int]) -> str:
    """Return human-readable description for a WMO weather code."""
    if code is None:
        return "Unavailable"
    return WMO_WEATHER_CODES.get(int(code), f"Unknown (WMO {code})")


def degrees_to_compass(degrees: Optional[float]) -> str:
    """Convert wind direction in degrees (0-360) to 16-point compass direction."""
    if degrees is None:
        return "N/A"
    idx = round((float(degrees) % 360) / 22.5) % 16
    return COMPASS_DIRECTIONS[idx]


def us_aqi_category(aqi: Optional[float]) -> str:
    """Return US AQI category label."""
    if aqi is None:
        return "Unavailable"
    val = float(aqi)
    if val <= 50:
        return "Good"
    if val <= 100:
        return "Moderate"
    if val <= 150:
        return "Unhealthy for sensitive groups"
    if val <= 200:
        return "Unhealthy"
    if val <= 300:
        return "Very unhealthy"
    return "Hazardous"
