"""Composition root: the only place that picks concrete implementations.

Views ask for a service here. Tests either build services directly with
fakes or override these factories.
"""

from __future__ import annotations

from functools import cache

from django.conf import settings
from django.core.cache import cache as django_cache

from planner.application.heatmap_service import HeatmapService
from planner.application.plan_trip import PlanTripService
from planner.application.route_finder import RouteFinder
from planner.infrastructure.caching import CachedGeocoder, CachedRouter, CachedWeatherProvider
from planner.infrastructure.clock import SystemClock
from planner.infrastructure.fallback_weather import FallbackWeatherProvider
from planner.infrastructure.geocoding import OpenMeteoGeocoder
from planner.infrastructure.http import JsonHttpClient
from planner.infrastructure.metno import MetNoWeather
from planner.infrastructure.routing import OsrmRouter
from planner.infrastructure.weather import OpenMeteoWeather


def _config() -> dict:
    return settings.PLANNER


@cache
def weather_provider() -> CachedWeatherProvider:
    cfg = _config()
    timeout = cfg["HTTP_TIMEOUT_SECONDS"]
    primary = OpenMeteoWeather(JsonHttpClient("weather", timeout), cfg["WEATHER_URL"])
    fallback = MetNoWeather(JsonHttpClient("weather", timeout), cfg["FALLBACK_WEATHER_URL"])
    return CachedWeatherProvider(
        FallbackWeatherProvider(primary, fallback), django_cache, cfg["CACHE_TTL_SECONDS"]
    )


@cache
def plan_trip_service() -> PlanTripService:
    cfg = _config()
    ttl = cfg["CACHE_TTL_SECONDS"]
    timeout = cfg["HTTP_TIMEOUT_SECONDS"]
    geocoder = CachedGeocoder(
        OpenMeteoGeocoder(JsonHttpClient("geocoding", timeout), cfg["GEOCODING_URL"]),
        django_cache,
        ttl,
    )
    router = CachedRouter(
        OsrmRouter(JsonHttpClient("routing", timeout), cfg["OSRM_URL"]), django_cache, ttl
    )
    return PlanTripService(geocoder, RouteFinder(router), weather_provider(), SystemClock())


@cache
def heatmap_service() -> HeatmapService:
    return HeatmapService(weather_provider(), SystemClock())
