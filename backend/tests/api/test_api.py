"""HTTP contract tests: request validation, response shape, error envelope."""

from datetime import timedelta

import pytest
from rest_framework.test import APIClient

from planner.api.views import HeatmapView, PlanView
from planner.application.heatmap_service import HeatmapService
from planner.application.plan_trip import PlanTripService
from planner.application.route_finder import RouteFinder
from planner.domain.models import LatLon
from planner.exceptions import UpstreamError, UpstreamRateLimitedError
from tests.fakes import (
    CHICAGO,
    NOW,
    ST_LOUIS,
    FakeGeocoder,
    FakeRouter,
    FakeWeather,
    FixedClock,
    line_route,
)

DEPARTURE = (NOW + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
VALID_BODY = {
    "origin": "Chicago, IL",
    "destination": "St. Louis, MO",
    "departure": DEPARTURE,
    "load_lb": 45000,
    "spacing_mi": 25,
}


class RaisingService:
    def __init__(self, exc: Exception) -> None:
        self.exc = exc

    def plan(self, request):
        raise self.exc

    def build(self, request):
        raise self.exc


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def fake_services(monkeypatch):
    route = line_route([CHICAGO.point, LatLon(40.2, -89.0), ST_LOUIS.point])
    plan_service = PlanTripService(
        FakeGeocoder(),
        RouteFinder(FakeRouter(direct=[route]), target=1),
        FakeWeather(),
        FixedClock(),
    )
    heatmap_service = HeatmapService(FakeWeather(), FixedClock())
    monkeypatch.setattr(PlanView, "service_factory", staticmethod(lambda: plan_service))
    monkeypatch.setattr(HeatmapView, "service_factory", staticmethod(lambda: heatmap_service))


def use_failing_plan_service(monkeypatch, exc: Exception) -> None:
    monkeypatch.setattr(PlanView, "service_factory", staticmethod(lambda: RaisingService(exc)))


class TestPlanEndpoint:
    def test_response_matches_contract(self, client, fake_services):
        response = client.post("/api/plan", VALID_BODY, format="json")
        assert response.status_code == 200
        body = response.json()

        assert set(body) == {
            "origin", "destination", "departure", "load_lb", "spacing_mi", "routes",
            "recommended_route_id", "recommendation_reason", "all_routes_unsafe",
            "notices", "corridor",
        }  # fmt: skip
        assert body["origin"]["name"] == CHICAGO.name
        assert body["departure"] == DEPARTURE
        assert body["recommended_route_id"] == 0
        assert body["recommendation_reason"].startswith("Only route found")

        route = body["routes"][0]
        assert set(route) == {
            "id", "label", "distance_mi", "duration_min", "geometry", "checkpoints", "summary",
        }  # fmt: skip
        assert route["geometry"][0] == [41.85003, -87.65005]  # [lat, lon]
        assert set(route["summary"]) == {
            "severe_mi",
            "high_mi",
            "no_travel_mi",
            "avg_risk",
            "worst",
        }

        checkpoint = route["checkpoints"][1]
        assert set(checkpoint) == {
            "lat", "lon", "mile", "eta", "wind_mph", "rain_in_hr", "snow_in_hr",
            "risk", "score", "reason",
        }  # fmt: skip
        assert checkpoint["mile"] == 25.0
        assert checkpoint["eta"].endswith("Z")
        assert checkpoint["risk"] == "Low"
        assert checkpoint["reason"].endswith("(Low)")

    def test_spacing_defaults_to_25(self, client, fake_services):
        body = {k: v for k, v in VALID_BODY.items() if k != "spacing_mi"}
        assert client.post("/api/plan", body, format="json").json()["spacing_mi"] == 25

    @pytest.mark.parametrize(
        ("override", "field"),
        [
            ({"origin": ""}, "origin"),
            ({"spacing_mi": 30}, "spacing_mi"),
            ({"load_lb": -1}, "load_lb"),
            ({"load_lb": 100_001}, "load_lb"),
            ({"departure": "tomorrow"}, "departure"),
            ({"destination": "chicago, il"}, "destination"),
        ],
    )
    def test_validation_errors(self, client, fake_services, override, field):
        response = client.post("/api/plan", {**VALID_BODY, **override}, format="json")
        assert response.status_code == 400
        error = response.json()["error"]
        assert error["code"] == "validation_error"
        assert field in error["fields"]
        assert error["message"]

    def test_missing_body(self, client, fake_services):
        response = client.post("/api/plan", {}, format="json")
        assert response.status_code == 400
        assert set(response.json()["error"]["fields"]) >= {"origin", "destination", "departure"}

    def test_business_rule_error_names_the_field(self, client, fake_services):
        past = (NOW - timedelta(days=1)).isoformat()
        response = client.post("/api/plan", {**VALID_BODY, "departure": past}, format="json")
        assert response.status_code == 400
        assert response.json()["error"] == {
            "code": "invalid_trip",
            "message": "Departure time is in the past.",
            "field": "departure",
        }

    def test_unknown_location(self, client, fake_services):
        response = client.post("/api/plan", {**VALID_BODY, "origin": "Atlantis"}, format="json")
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "location_not_found"
        assert response.json()["error"]["field"] == "origin"

    def test_rate_limited_upstream(self, client, monkeypatch):
        use_failing_plan_service(monkeypatch, UpstreamRateLimitedError("weather", 30))
        response = client.post("/api/plan", VALID_BODY, format="json")
        assert response.status_code == 503
        assert response["Retry-After"] == "30"
        error = response.json()["error"]
        assert error["code"] == "upstream_rate_limited"
        assert error["retry_after_s"] == 30
        assert "retry in about 30 s" in error["message"]

    def test_rate_limited_without_hint_defaults_to_60s(self, client, monkeypatch):
        use_failing_plan_service(monkeypatch, UpstreamRateLimitedError("routing"))
        response = client.post("/api/plan", VALID_BODY, format="json")
        assert response["Retry-After"] == "60"

    def test_upstream_down(self, client, monkeypatch):
        use_failing_plan_service(monkeypatch, UpstreamError("routing"))
        response = client.post("/api/plan", VALID_BODY, format="json")
        assert response.status_code == 502
        assert response.json()["error"]["code"] == "upstream_unavailable"

    def test_unexpected_error_is_not_leaked(self, client, monkeypatch):
        use_failing_plan_service(monkeypatch, RuntimeError("secret stack detail"))
        response = client.post("/api/plan", VALID_BODY, format="json")
        assert response.status_code == 500
        assert response.json()["error"]["code"] == "internal_error"
        assert "secret" not in response.content.decode()

    def test_wrong_method_uses_error_envelope(self, client):
        response = client.get("/api/plan")
        assert response.status_code == 405
        assert response.json()["error"]["code"] == "method_not_allowed"


HEATMAP_PARAMS = {
    "south": 38.1,
    "west": -90.7,
    "north": 42.4,
    "east": -87.1,
    "departure": DEPARTURE,
    "load_lb": 45000,
}


class TestHeatmapEndpoint:
    def test_response_shape(self, client, fake_services):
        response = client.get("/api/heatmap", HEATMAP_PARAMS)
        assert response.status_code == 200
        body = response.json()
        assert len(body["hours"]) == 49
        assert len(body["points"]) == 96
        assert set(body["points"][0]) == {"lat", "lon", "scores"}
        assert len(body["points"][0]["scores"]) == 49

    def test_missing_params(self, client, fake_services):
        response = client.get("/api/heatmap", {"south": 1})
        assert response.status_code == 400
        assert "north" in response.json()["error"]["fields"]

    def test_inverted_box(self, client, fake_services):
        response = client.get("/api/heatmap", {**HEATMAP_PARAMS, "south": 43})
        assert response.status_code == 400
        assert response.json()["error"]["field"] == "corridor"


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_cors_allows_configured_frontend_origin(client):
    response = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert response["Access-Control-Allow-Origin"] == "http://localhost:5173"


def test_cors_rejects_unknown_origin(client):
    response = client.get("/api/health", headers={"Origin": "https://evil.example"})
    assert "Access-Control-Allow-Origin" not in response
