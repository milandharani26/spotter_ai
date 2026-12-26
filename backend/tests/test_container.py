"""The composition root wires real adapters behind the caching decorators."""

from planner.application import container
from planner.application.heatmap_service import HeatmapService
from planner.application.plan_trip import PlanTripService
from planner.infrastructure.caching import CachedGeocoder, CachedRouter, CachedWeatherProvider
from planner.infrastructure.clock import SystemClock


def test_services_are_wired_with_cached_adapters():
    plan = container.plan_trip_service()
    assert isinstance(plan, PlanTripService)
    assert isinstance(plan._geocoder, CachedGeocoder)
    assert isinstance(plan._route_finder._router, CachedRouter)
    assert isinstance(plan._weather, CachedWeatherProvider)
    assert isinstance(container.heatmap_service(), HeatmapService)


def test_weather_provider_is_shared_between_use_cases():
    assert container.plan_trip_service()._weather is container.heatmap_service()._weather


def test_system_clock_is_timezone_aware():
    assert SystemClock().now().tzinfo is not None
