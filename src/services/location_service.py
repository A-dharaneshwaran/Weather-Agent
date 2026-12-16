"""Location resolution service using Open-Meteo Geocoding API and manual coordinates."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional
import requests
from timezonefinder import TimezoneFinder

from src.config import AppConfig
from src.utils.validators import validate_latitude, validate_longitude, validate_timezone


@dataclass
class LocationResult:
    """Resolved geographic location."""

    name: str
    latitude: float
    longitude: float
    timezone: str
    country: str = ""
    admin1: str = ""
    source: str = "geocoding"

    @property
    def display_name(self) -> str:
        parts = [self.name]
        if self.admin1:
            parts.append(self.admin1)
        if self.country:
            parts.append(self.country)
        return ", ".join(parts)


class LocationService:
    """Resolves locations by name (Open-Meteo Geocoding) or manual coordinates."""

    def __init__(self, config: Optional[AppConfig] = None) -> None:
        self.config = config or AppConfig()
        self._tf = TimezoneFinder()

    def search_by_name(self, query: str, count: int = 5) -> list[LocationResult]:
        """Search Open-Meteo Geocoding API for matching locations."""
        cleaned = (query or "").strip()
        if not cleaned:
            raise ValueError("Location name cannot be empty.")

        resp = requests.get(
            self.config.open_meteo_geocoding_url,
            params={"name": cleaned, "count": count, "language": "en", "format": "json"},
            timeout=self.config.request_timeout,
        )
        resp.raise_for_status()
        payload = resp.json()
        results = payload.get("results") or []
        locations: list[LocationResult] = []
        for item in results:
            tz = item.get("timezone") or self.resolve_timezone(
                item["latitude"], item["longitude"]
            )
            locations.append(
                LocationResult(
                    name=item.get("name", cleaned),
                    latitude=float(item["latitude"]),
                    longitude=float(item["longitude"]),
                    timezone=tz,
                    country=item.get("country", "") or "",
                    admin1=item.get("admin1", "") or "",
                    source="geocoding",
                )
            )
        return locations

    def resolve_timezone(self, latitude: float, longitude: float) -> str:
        """Resolve local IANA timezone from exact coordinates."""
        lat = validate_latitude(latitude)
        lon = validate_longitude(longitude)
        tz_name = self._tf.timezone_at(lat=lat, lng=lon)
        if not tz_name:
            return "UTC"
        return validate_timezone(tz_name)

    def from_manual_coordinates(
        self,
        latitude: float,
        longitude: float,
        label: Optional[str] = None,
    ) -> LocationResult:
        """Create a LocationResult from exact manual coordinates without altering them."""
        lat = validate_latitude(latitude)
        lon = validate_longitude(longitude)
        tz_name = self.resolve_timezone(lat, lon)
        name = (label or "").strip() or f"Coordinates ({lat:.4f}, {lon:.4f})"
        return LocationResult(
            name=name,
            latitude=lat,
            longitude=lon,
            timezone=tz_name,
            country="",
            admin1="",
            source="manual",
        )
