"""Report rendering service for HTML and plain-text weather briefings."""

from __future__ import annotations

import html
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from src.config import TEMPLATES_DIR


def _fmt(val: Any, suffix: str = "") -> str:
    if val is None or val == "":
        return "Unavailable"
    return f"{val}{suffix}"


def _esc(val: Any) -> str:
    return html.escape(str(val), quote=True)


class ReportService:
    """Renders structured weather, AQI, and AI guidance into HTML and plain text."""

    def render(
        self,
        location: dict[str, Any],
        weather: dict[str, Any],
        air_quality: dict[str, Any],
        ai_briefing: dict[str, Any],
        groq_model: str,
    ) -> dict[str, str]:
        """Return subject, html_body, and text_body."""
        tz_name = location.get("timezone") or weather.get("timezone") or "UTC"
        tz = ZoneInfo(tz_name)
        generated_at = datetime.now(tz).strftime("%Y-%m-%d %H:%M:%S %Z")
        observed_at = weather.get("observed_at", "Unavailable")

        loc_parts = [location.get("name", "Unknown")]
        if location.get("admin1"):
            loc_parts.append(location["admin1"])
        if location.get("country"):
            loc_parts.append(location["country"])
        location_display = ", ".join(loc_parts)
        lat = f"{float(location['latitude']):.4f}"
        lon = f"{float(location['longitude']):.4f}"

        cur = weather.get("current", {})
        daily = weather.get("daily", {})
        hourly = weather.get("hourly_next_12", [])
        travel = ai_briefing.get("travel_guidance", {})
        precautions = ai_briefing.get("precautions", [])

        # Air quality summary string
        if air_quality.get("available"):
            aqi_str = (
                f"US AQI {_fmt(air_quality.get('us_aqi'))} ({air_quality.get('us_aqi_category', 'Unavailable')}), "
                f"PM2.5 {_fmt(air_quality.get('pm2_5'))}, PM10 {_fmt(air_quality.get('pm10'))}"
            )
        else:
            aqi_str = "Unavailable"

        current_fields = [
            ("Condition", _fmt(cur.get("condition"))),
            (
                "Temperature",
                f"{_fmt(cur.get('temperature_c'), ' °C')} (feels like {_fmt(cur.get('apparent_temperature_c'), ' °C')})",
            ),
            ("Humidity", _fmt(cur.get("humidity_pct"), "%")),
            ("Rain now", _fmt(cur.get("rain_mm"), " mm")),
            ("Cloud cover", _fmt(cur.get("cloud_cover_pct"), "%")),
            (
                "Wind",
                f"{_fmt(cur.get('wind_speed_kmh'), ' km/h')} {cur.get('wind_direction_compass', '')}, "
                f"gusts {_fmt(cur.get('wind_gusts_kmh'), ' km/h')}",
            ),
            ("Surface pressure", _fmt(cur.get("surface_pressure_hpa"), " hPa")),
            ("Visibility", _fmt(cur.get("visibility_km"), " km")),
            ("Air quality", aqi_str),
        ]

        daily_fields = [
            ("Outlook", _fmt(daily.get("dominant_condition"))),
            (
                "High / Low",
                f"{_fmt(daily.get('temp_max_c'), ' °C')} / {_fmt(daily.get('temp_min_c'), ' °C')}",
            ),
            (
                "Rain chance (max) / total",
                f"{_fmt(daily.get('precipitation_probability_max_pct'), '%')} / {_fmt(daily.get('precipitation_sum_mm'), ' mm')}",
            ),
            ("UV index (max)", _fmt(daily.get("uv_index_max"))),
            (
                "Maximum wind",
                f"{_fmt(daily.get('wind_speed_max_kmh'), ' km/h')} (gusts {_fmt(daily.get('wind_gusts_max_kmh'), ' km/h')})",
            ),
            (
                "Sunrise / Sunset",
                f"{_fmt(daily.get('sunrise'))} / {_fmt(daily.get('sunset'))}",
            ),
        ]

        travel_fields = [
            ("Summary", _fmt(travel.get("summary"))),
            ("Umbrella", _fmt(travel.get("umbrella"))),
            ("Car", _fmt(travel.get("car"))),
            ("Bike", _fmt(travel.get("bike"))),
            ("Recommended mode", _fmt(travel.get("recommended_mode"))),
            ("Clothing", _fmt(travel.get("clothing"))),
            ("Health", _fmt(travel.get("health"))),
            ("Best time to go out", _fmt(travel.get("best_time_to_go_out"))),
        ]

        current_rows_html = "\n".join(
            f"<tr><td><strong>{_esc(k)}</strong></td><td>{_esc(v)}</td></tr>"
            for k, v in current_fields
        )
        daily_rows_html = "\n".join(
            f"<tr><td><strong>{_esc(k)}</strong></td><td>{_esc(v)}</td></tr>"
            for k, v in daily_fields
        )
        hourly_rows_html = "\n".join(
            "<tr>"
            f"<td>{_esc(h.get('time_label', 'N/A'))}</td>"
            f"<td>{_esc(h.get('condition', 'Unavailable'))}</td>"
            f"<td>{_esc(_fmt(h.get('temperature_c'), ' °C'))}</td>"
            f"<td>{_esc(_fmt(h.get('precipitation_probability_pct'), '%'))}</td>"
            f"<td>{_esc(_fmt(h.get('rain_mm'), ' mm'))}</td>"
            f"<td>{_esc(_fmt(h.get('wind_speed_kmh'), ' km/h'))}</td>"
            f"<td>{_esc(_fmt(h.get('visibility_km'), ' km'))}</td>"
            "</tr>"
            for h in hourly
        )
        travel_rows_html = "\n".join(
            f"<tr><td><strong>{_esc(k)}</strong></td><td>{_esc(v)}</td></tr>"
            for k, v in travel_fields
        )
        precaution_rows_html = "\n".join(
            f"<tr><td>{idx}</td><td>{_esc(item)}</td></tr>"
            for idx, item in enumerate(precautions, start=1)
        ) or "<tr><td>1</td><td>No specific precautions listed.</td></tr>"

        html_template = (TEMPLATES_DIR / "weather_email.html").read_text(encoding="utf-8")
        html_body = (
            html_template.replace("{{location_display}}", _esc(location_display))
            .replace("{{latitude}}", _esc(lat))
            .replace("{{longitude}}", _esc(lon))
            .replace("{{observed_at}}", _esc(observed_at))
            .replace("{{generated_at}}", _esc(generated_at))
            .replace("{{current_rows}}", current_rows_html)
            .replace("{{daily_rows}}", daily_rows_html)
            .replace("{{hourly_rows}}", hourly_rows_html)
            .replace("{{travel_rows}}", travel_rows_html)
            .replace("{{precaution_rows}}", precaution_rows_html)
            .replace("{{groq_model}}", _esc(groq_model))
            .replace("{{timezone}}", _esc(tz_name))
        )

        # Plain-text rendering
        current_text = "\n".join(f"- {k}: {v}" for k, v in current_fields)
        daily_text = "\n".join(f"- {k}: {v}" for k, v in daily_fields)
        hourly_text = "\n".join(
            f"- {h.get('time_label', 'N/A')} | {h.get('condition', 'Unavailable')} | "
            f"{_fmt(h.get('temperature_c'), ' °C')} | Rain: {_fmt(h.get('precipitation_probability_pct'), '%')} "
            f"({_fmt(h.get('rain_mm'), ' mm')}) | Wind: {_fmt(h.get('wind_speed_kmh'), ' km/h')} | "
            f"Vis: {_fmt(h.get('visibility_km'), ' km')}"
            for h in hourly
        )
        travel_text = "\n".join(f"- {k}: {v}" for k, v in travel_fields)
        precaution_text = "\n".join(
            f"{idx}. {item}" for idx, item in enumerate(precautions, start=1)
        ) or "1. No specific precautions listed."

        txt_template = (TEMPLATES_DIR / "weather_email.txt").read_text(encoding="utf-8")
        text_body = (
            txt_template.replace("{{location_display}}", location_display)
            .replace("{{latitude}}", lat)
            .replace("{{longitude}}", lon)
            .replace("{{observed_at}}", str(observed_at))
            .replace("{{generated_at}}", generated_at)
            .replace("{{current_text}}", current_text)
            .replace("{{daily_text}}", daily_text)
            .replace("{{hourly_text}}", hourly_text)
            .replace("{{travel_text}}", travel_text)
            .replace("{{precaution_text}}", precaution_text)
            .replace("{{groq_model}}", groq_model)
            .replace("{{timezone}}", tz_name)
        )

        subject = f"Weather Briefing: {location_display} ({observed_at})"
        return {
            "subject": subject,
            "html_body": html_body,
            "text_body": text_body,
        }
