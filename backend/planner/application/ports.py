"""Interfaces the use cases depend on (dependency inversion).

Concrete adapters live in ``planner.infrastructure``; tests supply fakes.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Any, Protocol

from planner.domain.models import HourlySeries, LatLon, Place, RawRoute


class Geocoder(Protocol):
    def geocode(self, query: str) -> Place:
        """Resolve free text to a place. Raises LocationNotFoundError."""
        ...


class Router(Protocol):
    def route(self, waypoints: Sequence[LatLon], *, alternatives: int = 0) -> list[RawRoute]:
        """Driving routes through ``waypoints``. Raises RouteNotFoundError."""
        ...


class WeatherProvider(Protocol):
    def hourly(
        self, points: Sequence[LatLon], start: datetime, end: datetime
    ) -> list[HourlySeries]:
        """Hourly series for each point (same order), covering [start, end] UTC."""
        ...


class Clock(Protocol):
    def now(self) -> datetime: ...


class Cache(Protocol):
    """Subset of Django's cache API the adapters use."""

    def get(self, key: str, default: Any = None) -> Any: ...

    def set(self, key: str, value: Any, timeout: int | None = None) -> None: ...

    def get_many(self, keys: Sequence[str]) -> dict[str, Any]: ...

    def set_many(self, data: dict[str, Any], timeout: int | None = None) -> list[str]: ...
