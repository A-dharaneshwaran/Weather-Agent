"""Deterministic Best-Time-To-Go-Out calculation engine."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

THUNDERSTORM_CODES = {95, 96, 99}


@dataclass
class ActivityThresholds:
    """Configurable thresholds for outdoor activity scoring."""

    max_temp_c: float = 35.0
    min_temp_c: float = 5.0
    max_rain_prob_pct: float = 40.0
    max_rain_mm: float = 0.5
    max_wind_kmh: float = 30.0
    max_gust_kmh: float = 45.0
    max_uv: float = 8.0
    min_visibility_km: float = 3.0


ACTIVITY_PROFILES: dict[str, ActivityThresholds] = {
    "general": ActivityThresholds(),
    "walking": ActivityThresholds(max_temp_c=33.0, max_wind_kmh=25.0, max_rain_prob_pct=35.0),
    "cycling": ActivityThresholds(max_temp_c=32.0, max_wind_kmh=22.0, max_gust_kmh=35.0, max_rain_prob_pct=25.0),
    "bike": ActivityThresholds(max_temp_c=35.0, max_wind_kmh=28.0, max_gust_kmh=40.0, max_rain_prob_pct=30.0, min_visibility_km=4.0),
    "car": ActivityThresholds(max_temp_c=45.0, min_temp_c=-20.0, max_rain_prob_pct=75.0, max_rain_mm=5.0, max_wind_kmh=50.0, max_gust_kmh=65.0, max_uv=12.0, min_visibility_km=2.0),
    "exercise": ActivityThresholds(max_temp_c=30.0, min_temp_c=8.0, max_wind_kmh=25.0, max_rain_prob_pct=30.0, max_uv=7.0),
}


class RecommendationEngine:
    """Evaluates hourly forecast entries to identify optimal outdoor windows."""

    def recommend_best_windows(
        self,
        hourly_next_12: list[dict[str, Any]],
        activity: str = "general",
        air_quality: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Return candidate time windows and a summary for the given activity."""
        if not hourly_next_12:
            return {
                "activity": activity,
                "windows": [],
                "summary": "Unavailable: No hourly forecast data available to determine a suitable window.",
                "note": "Automated recommendation based on forecast thresholds, not an official safety assessment.",
            }

        profile = ACTIVITY_PROFILES.get(activity.lower(), ACTIVITY_PROFILES["general"])
        aqi_val = (air_quality or {}).get("us_aqi")
        if aqi_val is not None and float(aqi_val) > 150:
            return {
                "activity": activity,
                "windows": [],
                "summary": f"No ideal outdoor window recommended due to poor air quality (US AQI {aqi_val}).",
                "note": "Automated recommendation based on forecast thresholds, not an official safety assessment.",
            }

        suitable_hours: list[dict[str, Any]] = []
        for hour in hourly_next_12:
            if self._is_hour_suitable(hour, profile):
                suitable_hours.append(hour)

        if not suitable_hours:
            return {
                "activity": activity,
                "windows": [],
                "summary": "No ideal outdoor window identified in the next 12 hours under current thresholds.",
                "note": "Automated recommendation based on forecast thresholds, not an official safety assessment.",
            }

        # Group contiguous suitable hours into windows
        windows: list[dict[str, str]] = []
        indices = [hourly_next_12.index(h) for h in suitable_hours]
        start_i = indices[0]
        prev_i = indices[0]
        for idx in indices[1:]:
            if idx == prev_i + 1:
                prev_i = idx
            else:
                windows.append(
                    {
                        "start": hourly_next_12[start_i]["time_label"],
                        "end": hourly_next_12[prev_i]["time_label"],
                    }
                )
                start_i = idx
                prev_i = idx
        windows.append(
            {
                "start": hourly_next_12[start_i]["time_label"],
                "end": hourly_next_12[prev_i]["time_label"],
            }
        )

        window_strs = [
            f"{w['start']}–{w['end']}" if w["start"] != w["end"] else w["start"]
            for w in windows
        ]
        return {
            "activity": activity,
            "windows": windows,
            "summary": f"Best automated window(s) for {activity}: {', '.join(window_strs)} (automated recommendation, not an official safety assessment).",
            "note": "Automated recommendation based on forecast thresholds, not an official safety assessment.",
        }

    @staticmethod
    def _is_hour_suitable(hour: dict[str, Any], t: ActivityThresholds) -> bool:
        code = hour.get("weather_code")
        if code in THUNDERSTORM_CODES:
            return False

        temp = hour.get("apparent_temperature_c") or hour.get("temperature_c")
        if temp is not None and (temp > t.max_temp_c or temp < t.min_temp_c):
            return False

        rain_prob = hour.get("precipitation_probability_pct")
        if rain_prob is not None and rain_prob > t.max_rain_prob_pct:
            return False

        rain_mm = hour.get("precipitation_mm")
        if rain_mm is not None and rain_mm > t.max_rain_mm:
            return False

        wind = hour.get("wind_speed_kmh")
        if wind is not None and wind > t.max_wind_kmh:
            return False

        gusts = hour.get("wind_gusts_kmh")
        if gusts is not None and gusts > t.max_gust_kmh:
            return False

        uv = hour.get("uv_index")
        if uv is not None and uv > t.max_uv:
            return False

        vis = hour.get("visibility_km")
        if vis is not None and vis < t.min_visibility_km:
            return False

        return True
