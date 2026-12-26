"""Open-Meteo geocoding adapter (D15)."""

from __future__ import annotations

import re
from typing import Any

from planner.domain.models import LatLon, Place
from planner.exceptions import LocationNotFoundError, UpstreamBadResponseError
from planner.infrastructure.http import JsonHttpClient

_COORDINATES = re.compile(r"^\s*(-?\d{1,3}(?:\.\d+)?)\s*,\s*(-?\d{1,3}(?:\.\d+)?)\s*$")

US_STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California",
    "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia",
    "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois",
    "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana",
    "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan",
    "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri", "MT": "Montana",
    "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey",
    "NM": "New Mexico", "NY": "New York", "NC": "North Carolina", "ND": "North Dakota",
    "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania",
    "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee",
    "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington",
    "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
}  # fmt: skip


def parse_coordinates(text: str) -> LatLon | None:
    """Accept "41.85, -87.65" style input; ``None`` if it isn't coordinates."""
    match = _COORDINATES.match(text)
    if not match:
        return None
    lat, lon = float(match.group(1)), float(match.group(2))
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return LatLon(lat, lon)


def split_query(text: str) -> tuple[str, str | None]:
    """ "Chicago, IL" -> ("Chicago", "IL"). Only the first comma splits."""
    name, _, qualifier = text.partition(",")
    return name.strip(), (qualifier.strip() or None)


def _qualifier_matches(result: dict[str, Any], qualifier: str) -> bool:
    wanted = qualifier.strip().lower()
    expanded = US_STATES.get(qualifier.strip().upper(), "").lower()
    fields = {
        str(result.get("admin1") or "").lower(),
        str(result.get("country") or "").lower(),
        str(result.get("country_code") or "").lower(),
    }
    return wanted in fields or (bool(expanded) and expanded in fields)


def pick_result(results: list[dict[str, Any]], qualifier: str | None) -> dict[str, Any] | None:
    """Best match: filter by qualifier (state/country), then most populous."""
    candidates = [r for r in results if qualifier is None or _qualifier_matches(r, qualifier)]
    if not candidates:
        return None
    return max(candidates, key=lambda r: r.get("population") or 0)


def display_name(result: dict[str, Any]) -> str:
    parts = [result.get("name"), result.get("admin1"), result.get("country_code")]
    return ", ".join(str(p) for p in parts if p)


class OpenMeteoGeocoder:
    service = "geocoding"

    def __init__(self, http: JsonHttpClient, url: str) -> None:
        self._http = http
        self._url = url

    def geocode(self, query: str) -> Place:
        coordinates = parse_coordinates(query)
        if coordinates:
            return Place(name=f"{coordinates.lat:.4f}, {coordinates.lon:.4f}", point=coordinates)

        name, qualifier = split_query(query)
        if len(name) < 2:
            raise LocationNotFoundError(query)

        result = self._http.get(
            self._url, params={"name": name, "count": 10, "language": "en", "format": "json"}
        )
        if result.status != 200 or not isinstance(result.payload, dict):
            raise UpstreamBadResponseError(self.service, f"HTTP {result.status}")

        chosen = pick_result(result.payload.get("results") or [], qualifier)
        if chosen is None:
            raise LocationNotFoundError(query)
        return Place(
            name=display_name(chosen),
            point=LatLon(float(chosen["latitude"]), float(chosen["longitude"])),
            timezone=chosen.get("timezone"),
        )
