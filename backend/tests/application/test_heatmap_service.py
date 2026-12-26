from datetime import UTC, datetime, timedelta

import pytest

from planner.application.heatmap_service import HeatmapRequest, HeatmapService
from planner.application.validation import forecast_horizon_end
from planner.domain.models import BoundingBox, WeatherSample
from planner.exceptions import InvalidTripError
from tests.fakes import NOW, FakeWeather, FixedClock

BOX = BoundingBox(38.1, -90.7, 42.4, -87.1)
DEPARTURE = NOW + timedelta(minutes=90)


def service(weather=None) -> HeatmapService:
    return HeatmapService(weather or FakeWeather(), FixedClock())


def test_grid_and_48_hour_window_from_departure_hour():
    weather = FakeWeather()
    heatmap = service(weather).build(HeatmapRequest(BOX, DEPARTURE, 20_000))
    assert len(heatmap.points) == 96
    assert len(heatmap.hours) == 49  # 0..48 inclusive
    assert heatmap.hours[0] == datetime(2026, 12, 23, 13, tzinfo=UTC)
    assert weather.calls == [(96, heatmap.hours[0], heatmap.hours[-1])]  # ONE batched call
    assert all(len(p.scores) == 49 for p in heatmap.points)


def test_scores_apply_load_rules_and_change_by_hour():
    def wind_builds(point, moment):
        return WeatherSample(40 if moment >= DEPARTURE + timedelta(hours=10) else 5, 0, 0)

    light = service(FakeWeather(wind_builds)).build(HeatmapRequest(BOX, DEPARTURE, 20_000))
    heavy = service(FakeWeather(wind_builds)).build(HeatmapRequest(BOX, DEPARTURE, 45_000))
    assert light.points[0].scores[0] == 1
    assert light.points[0].scores[-1] == 3  # High
    assert heavy.points[0].scores[-1] == 4  # Severe via load rule


@pytest.mark.parametrize(
    "box",
    [BoundingBox(42, -90, 38, -87), BoundingBox(38, -87, 42, -90), BoundingBox(0, 0, 45, 10)],
)
def test_invalid_corridor(box):
    with pytest.raises(InvalidTripError) as info:
        service().build(HeatmapRequest(box, DEPARTURE, 20_000))
    assert info.value.field == "corridor"


def test_departure_validated():
    with pytest.raises(InvalidTripError):
        service().build(HeatmapRequest(BOX, NOW - timedelta(hours=1), 20_000))


def test_forecast_horizon_counts_from_midnight_utc():
    assert forecast_horizon_end(NOW) == datetime(2027, 1, 7, 23, tzinfo=UTC)
