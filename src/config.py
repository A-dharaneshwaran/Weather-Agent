"""Application configuration management."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from dotenv import load_dotenv, set_key

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"
DATA_DIR = BASE_DIR / "data"
LOGS_DIR = BASE_DIR / "logs"
DB_PATH = DATA_DIR / "weather_agent.db"
SCHEDULER_DB_PATH = DATA_DIR / "scheduler_jobs.db"
TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"

# Ensure directories exist
DATA_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

if ENV_PATH.exists():
    load_dotenv(dotenv_path=ENV_PATH, override=False)


@dataclass
class AppConfig:
    """Runtime configuration for the Weather Email Agent."""

    groq_api_key: str = field(default_factory=lambda: os.getenv("GROQ_API_KEY", ""))
    groq_model: str = field(
        default_factory=lambda: os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
    )
    default_sender_gmail: str = field(
        default_factory=lambda: os.getenv("DEFAULT_SENDER_GMAIL", "")
    )
    default_receiver_email: str = field(
        default_factory=lambda: os.getenv("DEFAULT_RECEIVER_EMAIL", "")
    )
    app_timezone: str = field(default_factory=lambda: os.getenv("APP_TIMEZONE", "UTC"))
    log_level: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))
    db_path: Path = DB_PATH
    scheduler_db_path: Path = SCHEDULER_DB_PATH

    # API Endpoints
    open_meteo_geocoding_url: str = "https://geocoding-api.open-meteo.com/v1/search"
    open_meteo_forecast_url: str = "https://api.open-meteo.com/v1/forecast"
    open_meteo_air_quality_url: str = "https://air-quality-api.open-meteo.com/v1/air-quality"

    # Network & Retry
    request_timeout: int = 15
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_timeout: int = 20

    def reload(self) -> None:
        """Reload environment variables from .env."""
        if ENV_PATH.exists():
            load_dotenv(dotenv_path=ENV_PATH, override=True)
        self.groq_api_key = os.getenv("GROQ_API_KEY", "")
        self.groq_model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
        self.default_sender_gmail = os.getenv("DEFAULT_SENDER_GMAIL", "")
        self.default_receiver_email = os.getenv("DEFAULT_RECEIVER_EMAIL", "")
        self.app_timezone = os.getenv("APP_TIMEZONE", "UTC")
        self.log_level = os.getenv("LOG_LEVEL", "INFO")

    @staticmethod
    def update_env_var(key: str, value: str) -> None:
        """Persist a non-password or Groq key setting to .env."""
        if not ENV_PATH.exists():
            ENV_PATH.touch()
        set_key(str(ENV_PATH), key, value)
        os.environ[key] = value
