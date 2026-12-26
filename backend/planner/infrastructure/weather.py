"""Open-Meteo hourly forecast adapter."""

from __future__ import annotations

import logging
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from planner.domain.models import HourlySeries, LatLon
from planner.exceptions import UpstreamBadResponseError
from planner.infrastructure.http import JsonHttpClient

logger = logging.getLogger(__name__)

HOURLY_VARIABLES = "wind_speed_10m,rain,snowfall"
_TIME_FORMAT = "%Y-%m-%dT%H:%M"


def _values(hourly: dict[str, Any], name: str, expected: int) -> tuple[float, ...]:
    raw = hourly.get(name)
    if not isinstance(raw, list) or len(raw) != expected:
        raise UpstreamBadResponseError("weather", f"hourly.{name} missing or misaligned")
    missing = sum(v is None for v in raw)
    if missing:
        logger.warning("weather: %d null %s values treated as 0 (D10)", missing, name)
    return tuple(float(v) if v is not None else 0.0 for v in raw)


def parse_series(item: dict[str, Any]) -> HourlySeries:
    hourly = item.get("hourly")
    if not isinstance(hourly, dict) or not isinstance(hourly.get("time"), list):
        raise UpstreamBadResponseError("weather", "missing hourly block")
    times = tuple(datetime.strptime(t, _TIME_FORMAT).replace(tzinfo=UTC) for t in hourly["time"])
    n = len(times)
    return HourlySeries(
        times=times,
        wind_mph=_values(hourly, "wind_speed_10m", n),
        rain_in_hr=_values(hourly, "rain", n),
        snow_in_hr=_values(hourly, "snowfall", n),
    )


class OpenMeteoWeather:
    """All points go out in ONE request (POST form body, so no URL-length
    limit). Open-Meteo answers multi-location requests with a list in input
    order, or a bare object for a single location."""

    service = "weather"

    def __init__(self, http: JsonHttpClient, url: str) -> None:
        self._http = http
        self._url = url

    def hourly(
        self, points: Sequence[LatLon], start: datetime, end: datetime
    ) -> list[HourlySeries]:
        if not points:
            return []
        result = self._http.post_form(
            self._url,
            data={
                "latitude": ",".join(f"{p.lat:.4f}" for p in points),
                "longitude": ",".join(f"{p.lon:.4f}" for p in points),
                "hourly": HOURLY_VARIABLES,
                "wind_speed_unit": "mph",
                "precipitation_unit": "inch",
                "timezone": "GMT",
                "start_hour": start.astimezone(UTC).strftime(_TIME_FORMAT),
                "end_hour": end.astimezone(UTC).strftime(_TIME_FORMAT),
            },
        )
        payload = result.payload
        if result.status != 200:
            reason = payload.get("reason") if isinstance(payload, dict) else None
            raise UpstreamBadResponseError(self.service, f"HTTP {result.status}: {reason}")

        items = payload if isinstance(payload, list) else [payload]
        if len(items) != len(points):
            raise UpstreamBadResponseError(
                self.service, f"expected {len(points)} locations, got {len(items)}"
            )
        return [parse_series(item) for item in items]
