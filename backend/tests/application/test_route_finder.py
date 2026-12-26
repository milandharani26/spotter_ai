import pytest

from planner.application.route_finder import RouteFinder
from planner.domain.models import LatLon
from planner.exceptions import RouteNotFoundError, UpstreamError, UpstreamRateLimitedError
from tests.fakes import FakeRouter, line_route

A, B = LatLon(40.0, -90.0), LatLon(40.0, -88.0)
DIRECT = line_route([A, B])
ALT = line_route([A, LatLon(39.7, -89.0), B])
NORTH = line_route([A, LatLon(40.6, -89.0), B])
SOUTH = line_route([A, LatLon(39.4, -89.0), B])


def test_three_provider_routes_need_no_via_requests():
    router = FakeRouter(direct=[DIRECT, ALT, NORTH])
    routes = RouteFinder(router).find(A, B)
    assert len(routes) == 3
    assert len(router.calls) == 1
    assert router.calls[0][1] == 3  # alternatives=3 requested
    assert [r.label for r in routes] == ["Fastest", "Alternative", "Alternative"]


def test_generates_via_alternatives_when_provider_returns_fewer():
    router = FakeRouter(direct=[DIRECT], via=[[NORTH], [SOUTH], [], []])
    routes = RouteFinder(router).find(A, B)
    assert len(routes) == 3
    assert len(router.calls) == 1 + 4  # direct + four offset via-points
    assert all(len(waypoints) == 3 for waypoints, _ in router.calls[1:])
    assert routes[0].label == "Fastest"
    assert {r.label for r in routes[1:]} == {"Corridor to the north", "Corridor to the south"}


def test_unroutable_via_points_are_skipped():
    router = FakeRouter(
        direct=[DIRECT], via=[RouteNotFoundError(), [NORTH], UpstreamError("routing")]
    )
    assert len(RouteFinder(router).find(A, B)) == 2


def test_rate_limit_stops_generating_alternatives():
    router = FakeRouter(direct=[DIRECT], via=[UpstreamRateLimitedError("routing"), [NORTH]])
    routes = RouteFinder(router).find(A, B)
    assert len(routes) == 1
    assert len(router.calls) == 2


def test_no_provider_routes():
    with pytest.raises(RouteNotFoundError):
        RouteFinder(FakeRouter(direct=[])).find(A, B)
