from datetime import UTC, datetime, timedelta

from planner.domain.models import LatLon
from planner.infrastructure.caching import CachedGeocoder, CachedRouter, CachedWeatherProvider
from tests.fakes import CHICAGO, DictCache, FakeGeocoder, FakeRouter, FakeWeather, line_route

START = datetime(2026, 12, 23, 12, tzinfo=UTC)
END = START + timedelta(hours=3)


def test_geocoder_cached_by_normalised_query():
    inner = FakeGeocoder()
    cached = CachedGeocoder(inner, DictCache(), 60)
    assert cached.geocode("Chicago, IL") == CHICAGO
    assert cached.geocode("  chicago,   il ") == CHICAGO
    assert inner.calls == ["Chicago, IL"]


def test_router_cached_by_waypoints_and_alternatives():
    inner = FakeRouter(direct=[line_route([LatLon(0, 0), LatLon(0, 1)])])
    cached = CachedRouter(inner, DictCache(), 60)
    waypoints = [LatLon(0, 0), LatLon(0, 1)]
    cached.route(waypoints, alternatives=3)
    cached.route(waypoints, alternatives=3)
    cached.route(waypoints, alternatives=0)
    assert len(inner.calls) == 2


class TestCachedWeather:
    def test_dedupes_rounded_points_into_one_call(self):
        inner = FakeWeather()
        cached = CachedWeatherProvider(inner, DictCache(), 60)
        points = [LatLon(41.851, -87.651), LatLon(41.849, -87.649), LatLon(38.6, -90.2)]
        result = cached.hourly(points, START, END)
        assert len(result) == 3
        assert result[0] is result[1]  # same rounded cell
        assert inner.calls == [(2, START, END)]

    def test_only_misses_are_fetched(self):
        inner = FakeWeather()
        cached = CachedWeatherProvider(inner, DictCache(), 60)
        cached.hourly([LatLon(41.85, -87.65)], START, END)
        cached.hourly([LatLon(41.85, -87.65), LatLon(40, -89)], START, END)
        assert [c[0] for c in inner.calls] == [1, 1]

    def test_full_hit_makes_no_call(self):
        inner = FakeWeather()
        cached = CachedWeatherProvider(inner, DictCache(), 60)
        cached.hourly([LatLon(41.85, -87.65)], START, END)
        cached.hourly([LatLon(41.85, -87.65)], START, END)
        assert len(inner.calls) == 1

    def test_different_window_is_a_different_entry(self):
        inner = FakeWeather()
        cached = CachedWeatherProvider(inner, DictCache(), 60)
        cached.hourly([LatLon(41.85, -87.65)], START, END)
        cached.hourly([LatLon(41.85, -87.65)], START, END + timedelta(hours=1))
        assert len(inner.calls) == 2

    def test_works_with_djangos_cache_backend(self):
        from django.core.cache.backends.locmem import LocMemCache

        cache = LocMemCache("test", {})
        cached = CachedWeatherProvider(FakeWeather(), cache, 60)
        first = cached.hourly([LatLon(41.85, -87.65)], START, END)
        assert cached.hourly([LatLon(41.85, -87.65)], START, END) == first
