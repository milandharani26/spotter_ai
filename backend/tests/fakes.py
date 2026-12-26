"""Test doubles for the application ports + builders for domain objects."""

from __future__ import annotations

import itertools
from collections.abc import Callable, Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

from planner.domain.geo import cumulative_distances_mi
from planner.domain.models import HourlySeries, LatLon, Place, RawRoute, WeatherSample
from planner.exceptions import LocationNotFoundError

NOW = datetime(2026, 12, 23, 12, 0, tzinfo=UTC)
CHICAGO = Place("Chicago, Illinois, US", LatLon(41.85003, -87.65005), "America/Chicago")
ST_LOUIS = Place("St Louis, Missouri, US", LatLon(38.62727, -90.19789), "America/Chicago")


class FixedClock:
    def __init__(self, now: datetime = NOW) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now


class FakeGeocoder:
    def __init__(self, places: dict[str, Place] | None = None) -> None:
        self.places = places or {"chicago": CHICAGO, "st louis": ST_LOUIS}
        self.calls: list[str] = []

    def geocode(self, query: str) -> Place:
        self.calls.append(query)
        key = query.split(",")[0].strip().lower().replace(".", "")
        if key not in self.places:
            raise LocationNotFoundError(query)
        return self.places[key]


class FakeRouter:
    """Returns ``direct`` for 2-waypoint calls and ``via[i]`` per via call."""

    def __init__(
        self,
        direct: list[RawRoute],
        via: Sequence[list[RawRoute] | Exception] = (),
    ) -> None:
        self.direct = direct
        self.via = list(via)
        self.calls: list[tuple[tuple[LatLon, ...], int]] = []

    def route(self, waypoints: Sequence[LatLon], *, alternatives: int = 0) -> list[RawRoute]:
        self.calls.append((tuple(waypoints), alternatives))
        if len(waypoints) == 2:
            return list(self.direct)
        result = self.via.pop(0) if self.via else []
        if isinstance(result, Exception):
            raise result
        return list(result)


WeatherFn = Callable[[LatLon, datetime], WeatherSample]


def calm_weather(point: LatLon, moment: datetime) -> WeatherSample:
    return WeatherSample(wind_mph=5, rain_in_hr=0, snow_in_hr=0)


class FakeWeather:
    """Builds hourly series from a function of (point, hour)."""

    def __init__(self, fn: WeatherFn = calm_weather) -> None:
        self.fn = fn
        self.calls: list[tuple[int, datetime, datetime]] = []

    def hourly(
        self, points: Sequence[LatLon], start: datetime, end: datetime
    ) -> list[HourlySeries]:
        self.calls.append((len(points), start, end))
        hours = int((end - start) / timedelta(hours=1)) + 1
        times = tuple(start + timedelta(hours=h) for h in range(hours))
        result = []
        for p in points:
            samples = [self.fn(p, t) for t in times]
            result.append(
                HourlySeries(
                    times=times,
                    wind_mph=tuple(s.wind_mph for s in samples),
                    rain_in_hr=tuple(s.rain_in_hr for s in samples),
                    snow_in_hr=tuple(s.snow_in_hr for s in samples),
                )
            )
        return result


class DictCache:
    """In-memory stand-in for Django's cache API."""

    def __init__(self) -> None:
        self.store: dict[str, Any] = {}

    def get(self, key: str, default: Any = None) -> Any:
        return self.store.get(key, default)

    def set(self, key: str, value: Any, timeout: int | None = None) -> None:
        self.store[key] = value

    def get_many(self, keys: Sequence[str]) -> dict[str, Any]:
        return {k: self.store[k] for k in keys if k in self.store}

    def set_many(self, data: dict[str, Any], timeout: int | None = None) -> list[str]:
        self.store.update(data)
        return []


def line_route(
    points: Sequence[LatLon],
    *,
    mph: float = 60,
    densify: int = 20,
    label: str = "",
    distance_mi: float | None = None,
) -> RawRoute:
    """Polyline through ``points`` (densified) driven at constant ``mph``."""
    geometry: list[LatLon] = [points[0]]
    for a, b in itertools.pairwise(points):
        for k in range(1, densify + 1):
            t = k / densify
            geometry.append(LatLon(a.lat + (b.lat - a.lat) * t, a.lon + (b.lon - a.lon) * t))
    cumulative = cumulative_distances_mi(geometry)
    seconds = tuple(
        (cumulative[i + 1] - cumulative[i]) / mph * 3600 for i in range(len(geometry) - 1)
    )
    length = cumulative[-1]
    return RawRoute(
        geometry=tuple(geometry),
        distance_mi=distance_mi if distance_mi is not None else length,
        duration_min=length / mph * 60,
        segment_durations_s=seconds,
        label=label,
    )
