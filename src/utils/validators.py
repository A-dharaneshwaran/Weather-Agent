"""Input validation helpers."""

from __future__ import annotations

import re
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


def validate_email(email: str) -> bool:
    """Return True if email has a valid basic format."""
    if not email or not isinstance(email, str):
        return False
    return bool(EMAIL_REGEX.match(email.strip()))


def validate_latitude(lat: float) -> float:
    """Validate latitude in [-90, 90]."""
    try:
        val = float(lat)
    except (TypeError, ValueError) as exc:
        raise ValueError("Latitude must be a valid number.") from exc
    if not (-90.0 <= val <= 90.0):
        raise ValueError("Latitude must be between -90 and 90 degrees.")
    return val


def validate_longitude(lon: float) -> float:
    """Validate longitude in [-180, 180]."""
    try:
        val = float(lon)
    except (TypeError, ValueError) as exc:
        raise ValueError("Longitude must be a valid number.") from exc
    if not (-180.0 <= val <= 180.0):
        raise ValueError("Longitude must be between -180 and 180 degrees.")
    return val


def validate_timezone(tz_name: str) -> str:
    """Validate IANA timezone name."""
    if not tz_name or not isinstance(tz_name, str):
        raise ValueError("Timezone must be a non-empty string.")
    try:
        ZoneInfo(tz_name.strip())
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"Unknown timezone: {tz_name}") from exc
    return tz_name.strip()


def validate_date_str(date_str: str) -> str:
    """Validate YYYY-MM-DD date string."""
    try:
        datetime.strptime(date_str.strip(), "%Y-%m-%d")
    except ValueError as exc:
        raise ValueError("Date must be in YYYY-MM-DD format.") from exc
    return date_str.strip()


def validate_time_str(time_str: str) -> str:
    """Validate HH:MM (24-hour) time string."""
    try:
        datetime.strptime(time_str.strip(), "%H:%M")
    except ValueError as exc:
        raise ValueError("Time must be in HH:MM (24-hour) format.") from exc
    return time_str.strip()
