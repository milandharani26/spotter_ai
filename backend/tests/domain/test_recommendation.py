from datetime import UTC, datetime

import pytest

from planner.domain.models import (
    AssessedCheckpoint,
    AssessedRoute,
    Checkpoint,
    LatLon,
    RawRoute,
    RiskAssessment,
    RiskLevel,
    RouteSummary,
    WeatherSample,
)
from planner.domain.recommendation import format_duration, rank, recommend, summarize

L, M, H, S, NT = (
    RiskLevel.LOW,
    RiskLevel.MODERATE,
    RiskLevel.HIGH,
    RiskLevel.SEVERE,
    RiskLevel.NO_TRAVEL,
)
ETA = datetime(2026, 12, 24, tzinfo=UTC)
CALM = WeatherSample(0, 0, 0)


def assessed(level: RiskLevel, represented: float = 25) -> AssessedCheckpoint:
    return AssessedCheckpoint(
        checkpoint=Checkpoint(LatLon(0, 0), 0, ETA, represented),
        weather=CALM,
        risk=RiskAssessment(level, level.label),
    )


def route(
    route_id: int,
    *,
    severe: float = 0,
    high: float = 0,
    avg: float = 1.0,
    duration: float = 300,
    worst: RiskLevel = L,
) -> AssessedRoute:
    return AssessedRoute(
        id=route_id,
        route=RawRoute((LatLon(0, 0),), 100, duration),
        checkpoints=(),
        summary=RouteSummary(severe_mi=severe, high_mi=high, avg_risk=avg, worst=worst),
    )


class TestSummarize:
    def test_miles_average_and_worst(self):
        cps = [assessed(L, 0), assessed(H), assessed(S), assessed(NT), assessed(M, 10)]
        summary = summarize(cps)
        assert summary.severe_mi == 50  # Severe + No Travel (D4)
        assert summary.high_mi == 25
        assert summary.no_travel_mi == 25
        assert summary.avg_risk == pytest.approx((1 + 3 + 4 + 5 + 2) / 5)
        assert summary.worst is NT
        assert summary.has_no_travel

    def test_rounding_avoids_float_noise(self):
        cps = [assessed(H, 0.1), assessed(H, 0.2)]
        assert summarize(cps).high_mi == 0.3

    def test_empty_raises(self):
        with pytest.raises(ValueError):
            summarize([])


class TestRank:
    def test_order_of_criteria(self):
        routes = [
            route(0, severe=25),
            route(1, high=50),
            route(2, high=25, avg=2.0),
            route(3, high=25, avg=1.5, duration=400),
            route(4, high=25, avg=1.5, duration=350),
        ]
        assert [r.id for r in rank(routes)] == [4, 3, 2, 1, 0]

    def test_no_travel_routes_rank_last(self):
        routes = [route(0, severe=10, worst=NT), route(1, severe=50, worst=S)]
        assert [r.id for r in rank(routes)] == [1, 0]

    def test_full_tie_keeps_provider_order(self):
        assert [r.id for r in rank([route(1), route(0)])] == [0, 1]


class TestRecommend:
    def test_spec_example_reason(self):
        rec = recommend([route(0, high=75), route(1, high=50), route(2, high=100)])
        assert rec.route_id == 1
        assert rec.reason == "Fewest severe miles (0), then fewest high miles (50 vs 75/100)"
        assert rec.all_routes_unsafe is False

    def test_decided_by_first_criterion(self):
        rec = recommend([route(0, severe=25), route(1, severe=0, high=200)])
        assert rec.route_id == 1
        assert rec.reason == "Fewest severe miles (0 vs 25)"

    def test_decided_by_duration(self):
        rec = recommend([route(0, duration=400), route(1, duration=333)])
        assert rec.route_id == 1
        assert rec.reason.endswith("then shortest duration (5h 33m vs 6h 40m)")

    def test_partial_ties_continue_with_remaining_routes(self):
        rec = recommend([route(0, avg=1.2), route(1, avg=1.1), route(2, high=25)])
        assert rec.route_id == 1
        assert rec.reason == (
            "Fewest severe miles (0), then fewest high miles (0 vs 25), "
            "then lowest average risk (1.10 vs 1.20)"
        )

    def test_avoiding_no_travel_is_stated(self):
        rec = recommend([route(0, severe=5, worst=NT), route(1, severe=50, worst=S)])
        assert rec.route_id == 1
        assert rec.reason == "Avoids No Travel conditions (1 other route has them)"
        assert rec.all_routes_unsafe is False

    def test_all_routes_unsafe_recommends_least_bad(self):
        rec = recommend([route(0, severe=50, worst=NT), route(1, severe=25, worst=NT)])
        assert rec.route_id == 1
        assert rec.all_routes_unsafe is True
        assert rec.reason == "Fewest severe miles (25 vs 50)"

    def test_complete_tie(self):
        rec = recommend([route(0), route(1)])
        assert rec.route_id == 0
        assert rec.reason.endswith("tied with another route on every criterion")

    def test_single_route(self):
        rec = recommend([route(0, high=25)])
        assert rec.reason == "Only route found: 0 severe mi, 25 high mi"

    def test_no_routes_raises(self):
        with pytest.raises(ValueError):
            recommend([])


@pytest.mark.parametrize(("minutes", "text"), [(45, "45m"), (60, "1h 00m"), (398, "6h 38m")])
def test_format_duration(minutes, text):
    assert format_duration(minutes) == text
