"""Application logging with automatic secret redaction."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from src.config import LOGS_DIR
from src.utils.security import redact_secrets


class RedactingFormatter(logging.Formatter):
    """Logging formatter that redacts secrets from messages."""

    def format(self, record: logging.LogRecord) -> str:
        original = super().format(record)
        return redact_secrets(original)


def get_logger(name: str = "weather_agent", level: str = "INFO") -> logging.Logger:
    """Return a configured logger writing to logs/agent.log."""
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    numeric_level = getattr(logging, level.upper(), logging.INFO)
    logger.setLevel(numeric_level)

    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_file: Path = LOGS_DIR / "agent.log"

    file_handler = RotatingFileHandler(
        log_file, maxBytes=2 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    file_handler.setLevel(numeric_level)
    formatter = RedactingFormatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    logger.propagate = False
    return logger
