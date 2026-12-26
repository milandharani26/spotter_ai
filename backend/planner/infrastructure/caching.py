"""Caching decorators for the provider ports (open/closed principle).

They wrap any Geocoder / Router / WeatherProvider and add a TTL cache without
the wrapped adapter knowing about it. Keys are hashed so they're safe for
every Django cache backend.
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from datetime import datetime

from planner.application.ports import Cache, Geocoder, Router, WeatherProvider
from planner.domain.forecast import round_point
from planner.domain.models import HourlySeries, LatLon, Place, RawRoute

_KEY_VERSION = "v1"


def _key(namespace: str, raw: str) -> str:
    digest = hashlib.sha256(raw.encode()).hexdigest()[:32]
    return f"{namespace}:{_KEY_VERSION}:{digest}"


class CachedGeocoder:
    def __init__(self, inner: Geocoder, cache: Cache, ttl_s: int) -> None:
        self._inner, self._cache, self._ttl = inner, cache, ttl_s

    def geocode(self, query: str) -> Place:
        key = _key("geo", " ".join(query.lower().split()))
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        place = self._inner.geocode(query)
        self._cache.set(key, place, self._ttl)
        return place


class CachedRouter:
    def __init__(self, inner: Router, cache: Cache, ttl_s: int) -> None:
        self._inner, self._cache, self._ttl = inner, cache, ttl_s

    def route(self, waypoints: Sequence[LatLon], *, alternatives: int = 0) -> list[RawRoute]:
        raw = ";".join(f"{p.lat:.5f},{p.lon:.5f}" for p in waypoints) + f"|alt={alternatives}"
        key = _key("route", raw)
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        routes = self._inner.route(waypoints, alternatives=alternatives)
        self._cache.set(key, routes, self._ttl)
        return routes


class CachedWeatherProvider:
    """Per-location cache. Points are rounded (D13) and de-duplicated; only
    the cache misses are fetched, still in a single upstream call."""

    def __init__(self, inner: WeatherProvider, cache: Cache, ttl_s: int) -> None:
        self._inner, self._cache, self._ttl = inner, cache, ttl_s

    @staticmethod
    def _point_key(point: LatLon, start: datetime, end: datetime) -> str:
        raw = f"{point.lat:.2f},{point.lon:.2f}|{start:%Y%m%d%H}|{end:%Y%m%d%H}"
        return _key("wx", raw)

    def hourly(
        self, points: Sequence[LatLon], start: datetime, end: datetime
    ) -> list[HourlySeries]:
        rounded = [round_point(p) for p in points]
        keys = [self._point_key(p, start, end) for p in rounded]
        unique: dict[str, LatLon] = dict(zip(keys, rounded, strict=True))

        found: dict[str, HourlySeries] = self._cache.get_many(list(unique))
        missing = [k for k in unique if k not in found]
        if missing:
            fetched = self._inner.hourly([unique[k] for k in missing], start, end)
            fresh = dict(zip(missing, fetched, strict=True))
            self._cache.set_many(fresh, self._ttl)
            found.update(fresh)
        return [found[k] for k in keys]
