from datetime import UTC, datetime, timedelta, timezone

import pytest

from planner.domain.forecast import (
    floor_hour,
    hour_window,
    nearest_hour,
    round_point,
    weather_at,
)
from planner.domain.heatmap import grid_points, grid_shape
from planner.domain.models import BoundingBox, HourlySeries, LatLon

T0 = datetime(2026, 12, 24, 10, 0, tzinfo=UTC)


def series(hours: int = 5) -> HourlySeries:
    times = tuple(T0 + timedelta(hours=h) for h in range(hours))
    return HourlySeries(
        times=times,
        wind_mph=tuple(float(h) for h in range(hours)),
        rain_in_hr=(0.0,) * hours,
        snow_in_hr=(0.0,) * hours,
    )


class TestHours:
    def test_floor_hour_normalises_to_utc(self):
        local = datetime(2026, 12, 24, 4, 45, tzinfo=timezone(timedelta(hours=-6)))
        assert floor_hour(local) == T0

    @pytest.mark.parametrize(("minute", "expected_hour"), [(0, 10), (29, 10), (30, 11), (59, 11)])
    def test_nearest_hour(self, minute, expected_hour):
        assert nearest_hour(T0.replace(minute=minute)).hour == expected_hour

    def test_window_covers_rounding_of_last_eta(self):
        start, end = hour_window(T0.replace(minute=20), T0 + timedelta(hours=3, minutes=40))
        assert (start, end) == (T0, T0 + timedelta(hours=4))

    def test_window_minimum_length(self):
        _, end = hour_window(T0, T0, min_hours=48)
        assert end == T0 + timedelta(hours=48)


class TestWeatherAt:
    def test_picks_nearest_hour(self):
        assert weather_at(series(), T0 + timedelta(hours=2, minutes=31)).wind_mph == 3

    def test_clamps_before_and_after(self):
        assert weather_at(series(), T0 - timedelta(hours=5)).wind_mph == 0
        assert weather_at(series(), T0 + timedelta(hours=50)).wind_mph == 4

    def test_empty_series_raises(self):
        with pytest.raises(ValueError):
            weather_at(HourlySeries((), (), (), ()), T0)


def test_round_point():
    assert round_point(LatLon(41.85003, -87.65505)) == LatLon(41.85, -87.66)


class TestHeatmapGrid:
    def test_wide_box_has_12_columns(self):
        assert grid_shape(BoundingBox(38, -92, 42, -84)) == (8, 12)

    def test_tall_box_has_12_rows(self):
        assert grid_shape(BoundingBox(30, -91, 42, -89)) == (12, 8)

    def test_96_points_inside_box(self):
        box = BoundingBox(38.1, -90.7, 42.4, -87.1)
        points = grid_points(box)
        assert len(points) == 96
        assert all(box.south < p.lat < box.north and box.west < p.lon < box.east for p in points)
        assert len(set(points)) == 96
