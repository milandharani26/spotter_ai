import re

import pytest
import requests
import responses

from planner.domain.models import LatLon
from planner.exceptions import RouteNotFoundError, UpstreamBadResponseError
from planner.infrastructure.http import JsonHttpClient
from planner.infrastructure.routing import OsrmRouter, parse_route

BASE = "https://osrm.test"
ROUTE_URL = re.compile(rf"{BASE}/route/v1/driving/.*")

OSRM_ROUTE = {
    "distance": 1609.344 * 2,
    "duration": 180,
    "geometry": {"type": "LineString", "coordinates": [[-90, 40], [-90, 40.01], [-90, 40.02]]},
    "legs": [
        {"annotation": {"duration": [60.0]}},
        {"annotation": {"duration": [120.0]}},
    ],
}


@pytest.fixture
def router():
    return OsrmRouter(JsonHttpClient("routing", session=requests.Session()), BASE + "/")


def test_parse_route_converts_units_and_axis_order():
    route = parse_route(OSRM_ROUTE)
    assert route.geometry[0] == LatLon(40, -90)
    assert route.distance_mi == pytest.approx(2)
    assert route.duration_min == pytest.approx(3)
    assert route.segment_durations_s == (60.0, 120.0)  # legs concatenated


def test_parse_route_without_annotations():
    data = {**OSRM_ROUTE, "legs": [{}]}
    assert parse_route(data).segment_durations_s == ()


@responses.activate
def test_request_shape(router):
    responses.get(ROUTE_URL, json={"code": "Ok", "routes": [OSRM_ROUTE, OSRM_ROUTE]})
    routes = router.route([LatLon(40, -90), LatLon(41, -91)], alternatives=3)
    assert len(routes) == 2
    url = responses.calls[0].request.url
    assert "/driving/-90.000000,40.000000;-91.000000,41.000000?" in url
    for param in ("alternatives=3", "overview=full", "geometries=geojson", "annotations=duration"):
        assert param in url


@responses.activate
def test_no_alternatives_sends_false(router):
    responses.get(ROUTE_URL, json={"code": "Ok", "routes": [OSRM_ROUTE]})
    router.route([LatLon(40, -90), LatLon(40.5, -90), LatLon(41, -91)])
    assert "alternatives=false" in responses.calls[0].request.url


@responses.activate
@pytest.mark.parametrize("code", ["NoRoute", "NoSegment"])
def test_no_route(router, code):
    responses.get(ROUTE_URL, json={"code": code, "message": "x"}, status=400)
    with pytest.raises(RouteNotFoundError):
        router.route([LatLon(40, -90), LatLon(41, -91)])


@responses.activate
def test_unexpected_code(router):
    responses.get(ROUTE_URL, json={"code": "InvalidQuery"}, status=400)
    with pytest.raises(UpstreamBadResponseError):
        router.route([LatLon(40, -90), LatLon(41, -91)])


@responses.activate
def test_malformed_route(router):
    responses.get(ROUTE_URL, json={"code": "Ok", "routes": [{"distance": 1}]})
    with pytest.raises(UpstreamBadResponseError):
        router.route([LatLon(40, -90), LatLon(41, -91)])


def test_needs_two_waypoints(router):
    with pytest.raises(ValueError):
        router.route([LatLon(40, -90)])
