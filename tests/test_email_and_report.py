"""Tests for ReportService (HTML/TXT) and EmailService (SMTP)."""

from unittest.mock import MagicMock, patch

from src.services.email_service import EmailService
from src.services.report_service import ReportService


def test_report_rendering_and_html_escaping():
    svc = ReportService()
    loc = {"name": "Coimbatore <script>", "admin1": "TN", "country": "India", "latitude": 11.0018, "longitude": 76.9947, "timezone": "Asia/Kolkata"}
    weather = {
        "observed_at": "2026-12-16 13:15",
        "current": {"condition": "Mainly clear", "temperature_c": 29.6, "apparent_temperature_c": 32.0, "humidity_pct": 50, "rain_mm": 0.0, "cloud_cover_pct": 42, "wind_speed_kmh": 12.0, "wind_direction_compass": "NE", "wind_gusts_kmh": 32.0, "surface_pressure_hpa": 966.0, "visibility_km": 10.0},
        "daily": {"dominant_condition": "Mainly clear", "temp_max_c": 31.0, "temp_min_c": 21.0, "precipitation_probability_max_pct": 10, "precipitation_sum_mm": 0.0, "uv_index_max": 7.0, "wind_speed_max_kmh": 15.0, "wind_gusts_max_kmh": 35.0, "sunrise": "06:30", "sunset": "18:00"},
        "hourly_next_12": [{"time_label": "14:00", "condition": "Clear", "temperature_c": 30.0, "precipitation_probability_pct": 5, "rain_mm": 0.0, "wind_speed_kmh": 10.0, "visibility_km": 10.0}],
    }
    aq = {"available": True, "us_aqi": 68, "us_aqi_category": "Moderate", "pm2_5": 15.5, "pm10": 17.7}
    ai = {
        "travel_guidance": {"summary": "Good", "umbrella": "No", "car": "OK", "bike": "OK", "recommended_mode": "Car", "clothing": "Light", "health": "Hydrate", "best_time_to_go_out": "14:00"},
        "precautions": ["Stay hydrated"],
    }

    rendered = svc.render(loc, weather, aq, ai, "openai/gpt-oss-120b")
    assert "&lt;script&gt;" in rendered["html_body"]
    assert "US AQI 68 (Moderate)" in rendered["html_body"]
    assert "1. CURRENT CONDITIONS" in rendered["text_body"]


def test_email_service_smtp_success_and_failure():
    svc = EmailService()
    mock_smtp = MagicMock()
    with patch("src.services.email_service.smtplib.SMTP", return_value=mock_smtp):
        ok, msg = svc.send_email(
            "sender@gmail.com",
            "receiver@example.com",
            "Test",
            "<p>Hi</p>",
            "Hi",
            app_password="secret_app_password",
        )
    assert ok is True
    assert "accepted" in msg.lower()

    with patch("src.services.email_service.smtplib.SMTP", side_effect=OSError("Connection refused")):
        ok_fail, msg_fail = svc.send_email(
            "sender@gmail.com",
            "receiver@example.com",
            "Test",
            "<p>Hi</p>",
            "Hi",
            app_password="secret_app_password",
            max_retries=0,
        )
    assert ok_fail is False
    assert "secret_app_password" not in msg_fail
