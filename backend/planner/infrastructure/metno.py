"""MET Norway Locationforecast adapter used when Open-Meteo is rate-limited.

The compact forecast is global, keyless, and identified by User-Agent. It
returns one location per request, so this adapter is a fallback rather than
the primary batched Open-Meteo client.
"""

from __future__ import annotations

from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from typing import Any

from planner.domain.forecast import HOUR, floor_hour
from planner.domain.models import HourlySeries, LatLon
from planner.exceptions import UpstreamBadResponseError
from planner.infrastructure.http import JsonHttpClient

MPS_TO_MPH = 2.23693629205
MM_TO_IN = 1.0 / 25.4


def _parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)


def _symbol(block: dict[str, Any] | None) -> str:
    if not isinstance(block, dict):
        return ""
    summary = block.get("summary")
    if not isinstance(summary, dict):
        return ""
    return str(summary.get("symbol_code") or "")


def _precip_mm(block: dict[str, Any] | None) -> float | None:
    if not isinstance(block, dict):
        return None
    details = block.get("details")
    if not isinstance(details, dict) or details.get("precipitation_amount") is None:
        return None
    return float(details["precipitation_amount"])


def _is_snow(symbol: str, temp_c: float | None) -> bool:
    lowered = symbol.lower()
    if "snow" in lowered or "sleet" in lowered:
        return True
    return temp_c is not None and temp_c <= 0.0


def parse_compact(payload: dict[str, Any], start: datetime, end: datetime) -> HourlySeries:
    properties = payload.get("properties")
    if not isinstance(properties, dict) or not isinstance(properties.get("timeseries"), list):
        raise UpstreamBadResponseError("weather", "MET Norway response missing timeseries")

    samples: dict[datetime, tuple[float, float, float]] = {}
    six_hour: list[tuple[datetime, float, str, float | None]] = []

    for entry in properties["timeseries"]:
        if not isinstance(entry, dict) or "time" not in entry:
            continue
        moment = floor_hour(_parse_time(str(entry["time"])))
        data = entry.get("data") if isinstance(entry.get("data"), dict) else {}
        instant = data.get("instant") if isinstance(data.get("instant"), dict) else {}
        details = instant.get("details") if isinstance(instant.get("details"), dict) else {}
        wind_ms = float(details.get("wind_speed") or 0.0)
        temp_c = float(details["air_temperature"]) if details.get("air_temperature") is not None else None
        next_1 = data.get("next_1_hours") if isinstance(data.get("next_1_hours"), dict) else None
        next_6 = data.get("next_6_hours") if isinstance(data.get("next_6_hours"), dict) else None
        symbol = _symbol(next_1) or _symbol(next_6)
        precip_mm = _precip_mm(next_1)
        if precip_mm is None:
            six_mm = _precip_mm(next_6)
            if six_mm is not None:
                six_hour.append((moment, six_mm / 6.0, symbol, temp_c))
            precip_in = 0.0
        else:
            precip_in = precip_mm * MM_TO_IN
        wind_mph = wind_ms * MPS_TO_MPH
        if _is_snow(symbol, temp_c):
            samples[moment] = (wind_mph, 0.0, precip_in)
        else:
            samples[moment] = (wind_mph, precip_in, 0.0)

    for moment, precip_mm, symbol, temp_c in six_hour:
        precip_in = precip_mm * MM_TO_IN
        for offset in range(6):
            hour = moment + HOUR * offset
            if hour in samples:
                continue
            wind_mph = samples.get(moment, (0.0, 0.0, 0.0))[0]
            if _is_snow(symbol, temp_c):
                samples[hour] = (wind_mph, 0.0, precip_in)
            else:
                samples[hour] = (wind_mph, precip_in, 0.0)

    if not samples:
        raise UpstreamBadResponseError("weather", "MET Norway response had no usable hours")

    first = floor_hour(start)
    last = floor_hour(end)
    if last < first:
        last = first

    times: list[datetime] = []
    winds: list[float] = []
    rains: list[float] = []
    snows: list[float] = []
    known = sorted(samples)
    cursor = first
    while cursor <= last:
        if cursor in samples:
            wind, rain, snow = samples[cursor]
        else:
            nearest = min(known, key=lambda item: abs((item - cursor).total_seconds()))
            wind, rain, snow = samples[nearest]
        times.append(cursor)
        winds.append(wind)
        rains.append(rain)
        snows.append(snow)
        cursor += HOUR

    return HourlySeries(
        times=tuple(times),
        wind_mph=tuple(winds),
        rain_in_hr=tuple(rains),
        snow_in_hr=tuple(snows),
    )


class MetNoWeather:
    """Hourly imperial forecast from MET Norway, one request per point."""

    service = "weather"

    def __init__(self, http: JsonHttpClient, url: str) -> None:
        self._http = http
        self._url = url

    def hourly(
        self, points: Sequence[LatLon], start: datetime, end: datetime
    ) -> list[HourlySeries]:
        if not points:
            return []
        workers = min(8, len(points))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            return list(pool.map(lambda point: self._one(point, start, end), points))

    def _one(self, point: LatLon, start: datetime, end: datetime) -> HourlySeries:
        # A fresh client per call keeps requests.Session thread-safe under the pool.
        http = JsonHttpClient(self.service, timeout_s=self._http._timeout)
        result = http.get(
            self._url, params={"lat": f"{point.lat:.4f}", "lon": f"{point.lon:.4f}"}
        )
        if result.status != 200 or not isinstance(result.payload, dict):
            raise UpstreamBadResponseError(self.service, f"HTTP {result.status}")
        return parse_compact(result.payload, start, end)
