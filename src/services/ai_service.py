"""Groq AI Weather Intelligence Engine with strict JSON schema validation."""

from __future__ import annotations

import json
import time
from typing import Any, Optional
from groq import Groq

from src.config import AppConfig

REQUIRED_TOP_KEYS = {
    "weather_summary",
    "outdoor_suitability",
    "travel_guidance",
    "precautions",
    "additional_notes",
}

REQUIRED_TRAVEL_KEYS = {
    "summary",
    "umbrella",
    "car",
    "bike",
    "recommended_mode",
    "clothing",
    "health",
    "best_time_to_go_out",
}


def validate_ai_response(data: Any) -> dict[str, Any]:
    """Validate that Groq output matches the required structured JSON schema."""
    if not isinstance(data, dict):
        raise ValueError("AI response must be a JSON object.")

    missing = REQUIRED_TOP_KEYS - set(data.keys())
    if missing:
        raise ValueError(f"AI response missing required keys: {sorted(missing)}")

    if not isinstance(data["outdoor_suitability"], dict):
        raise ValueError("outdoor_suitability must be an object.")
    if "rating" not in data["outdoor_suitability"] or "explanation" not in data["outdoor_suitability"]:
        raise ValueError("outdoor_suitability must contain 'rating' and 'explanation'.")

    if not isinstance(data["travel_guidance"], dict):
        raise ValueError("travel_guidance must be an object.")
    missing_travel = REQUIRED_TRAVEL_KEYS - set(data["travel_guidance"].keys())
    if missing_travel:
        raise ValueError(f"travel_guidance missing keys: {sorted(missing_travel)}")

    if not isinstance(data["precautions"], list):
        raise ValueError("precautions must be a list of strings.")
    if not isinstance(data["additional_notes"], list):
        raise ValueError("additional_notes must be a list of strings.")

    return data


class AIService:
    """Generates structured weather intelligence briefings using Groq."""

    def __init__(self, config: Optional[AppConfig] = None) -> None:
        self.config = config or AppConfig()

    def _get_client(self) -> Groq:
        if not self.config.groq_api_key or self.config.groq_api_key == "your_groq_api_key_here":
            raise ValueError("GROQ_API_KEY is not configured.")
        return Groq(api_key=self.config.groq_api_key)

    def test_connection(self) -> tuple[bool, str]:
        """Validate Groq API key and configured model availability."""
        try:
            client = self._get_client()
            models = client.models.list()
            available_ids = [m.id for m in getattr(models, "data", [])]
            if self.config.groq_model in available_ids:
                return True, f"Connected. Model '{self.config.groq_model}' is available."
            return (
                True,
                f"Connected, but configured model '{self.config.groq_model}' was not listed. "
                f"Available sample: {', '.join(available_ids[:5])}",
            )
        except Exception as exc:
            return False, f"Groq connection failed: {exc}"

    def generate_briefing(
        self,
        location_name: str,
        weather_data: dict[str, Any],
        air_quality_data: dict[str, Any],
        recommendation_data: dict[str, Any],
        max_retries: int = 2,
    ) -> dict[str, Any]:
        """Send structured weather/AQI/window data to Groq and return validated JSON."""
        client = self._get_client()
        system_prompt = (
            "You are a meteorological intelligence and travel-guidance assistant. "
            "Analyze ONLY the provided weather, air quality, and automated time-window data. "
            "RULES:\n"
            "- Do NOT invent weather values, air-quality readings, or official weather alerts.\n"
            "- Distinguish current observations from hourly/daily forecasts.\n"
            "- If data is missing or 'Unavailable', state that explicitly.\n"
            "- Avoid unsupported medical claims and never guarantee driving or cycling is safe.\n"
            "- Return ONLY valid JSON matching the exact schema requested."
        )

        payload = {
            "location": location_name,
            "weather": weather_data,
            "air_quality": air_quality_data,
            "automated_best_time": recommendation_data,
            "required_schema": {
                "weather_summary": "string",
                "outdoor_suitability": {"rating": "string", "explanation": "string"},
                "travel_guidance": {
                    "summary": "string",
                    "umbrella": "string",
                    "car": "string",
                    "bike": "string",
                    "recommended_mode": "string",
                    "clothing": "string",
                    "health": "string",
                    "best_time_to_go_out": "string",
                },
                "precautions": ["string"],
                "additional_notes": ["string"],
            },
        }

        last_err: Optional[Exception] = None
        for attempt in range(max_retries + 1):
            try:
                response = client.chat.completions.create(
                    model=self.config.groq_model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
                    ],
                    temperature=0.2,
                    response_format={"type": "json_object"},
                )
                content = response.choices[0].message.content
                parsed = json.loads(content)
                return validate_ai_response(parsed)
            except Exception as exc:
                last_err = exc
                if attempt < max_retries:
                    time.sleep(1.0 * (attempt + 1))

        raise RuntimeError(f"Groq briefing generation failed after retries: {last_err}")
