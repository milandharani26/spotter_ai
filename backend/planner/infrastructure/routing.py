"""OSRM routing adapter."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from planner.domain.models import LatLon, RawRoute
from planner.exceptions import RouteNotFoundError, UpstreamBadResponseError
from planner.infrastructure.http import JsonHttpClient

METERS_PER_MILE = 1609.344
_NO_ROUTE_CODES = {"NoRoute", "NoSegment"}


def parse_route(data: dict[str, Any]) -> RawRoute:
    """OSRM route JSON -> RawRoute. GeoJSON is [lon, lat]; we store lat/lon."""
    coordinates = data["geometry"]["coordinates"]
    geometry = tuple(LatLon(lat=float(lat), lon=float(lon)) for lon, lat in coordinates)
    durations: list[float] = []
    for leg in data.get("legs", []):
        durations.extend(float(d) for d in leg.get("annotation", {}).get("duration", []))
    return RawRoute(
        geometry=geometry,
        distance_mi=float(data["distance"]) / METERS_PER_MILE,
        duration_min=float(data["duration"]) / 60,
        segment_durations_s=tuple(durations),
    )


class OsrmRouter:
    service = "routing"

    def __init__(self, http: JsonHttpClient, base_url: str) -> None:
        self._http = http
        self._base_url = base_url.rstrip("/")

    def route(self, waypoints: Sequence[LatLon], *, alternatives: int = 0) -> list[RawRoute]:
        if len(waypoints) < 2:
            raise ValueError("a route needs at least two waypoints")
        coords = ";".join(f"{p.lon:.6f},{p.lat:.6f}" for p in waypoints)
        result = self._http.get(
            f"{self._base_url}/route/v1/driving/{coords}",
            params={
                "alternatives": str(alternatives) if alternatives else "false",
                "overview": "full",
                "geometries": "geojson",
                "annotations": "duration,distance",
                "steps": "false",
            },
        )
        payload = result.payload if isinstance(result.payload, dict) else {}
        code = payload.get("code")
        if code in _NO_ROUTE_CODES:
            raise RouteNotFoundError()
        if result.status != 200 or code != "Ok":
            raise UpstreamBadResponseError(self.service, f"HTTP {result.status} code={code}")
        try:
            return [parse_route(r) for r in payload.get("routes", [])]
        except (KeyError, TypeError, ValueError) as exc:
            raise UpstreamBadResponseError(self.service, f"malformed route: {exc}") from exc
