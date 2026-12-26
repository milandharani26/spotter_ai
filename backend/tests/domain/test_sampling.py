from datetime import UTC, datetime, timedelta

import pytest

from planner.domain.geo import cumulative_distances_mi
from planner.domain.models import LatLon, RawRoute
from planner.domain.sampling import (
    FALLBACK_SPEED_MPH,
    build_timeline,
    checkpoint_count,
    choose_spacing,
    mile_marks,
    sample_checkpoints,
)

DEPARTURE = datetime(2026, 12, 24, 12, 0, tzinfo=UTC)


def straight_route(
    miles: float, vertices: int = 101, *, durations: bool = True, duration_min: float | None = None
) -> RawRoute:
    """A due-north route of ``miles`` length (1 degree latitude ~ 69.09 mi)."""
    degrees = miles / 69.09
    geometry = tuple(LatLon(40 + degrees * i / (vertices - 1), -90) for i in range(vertices))
    real = cumulative_distances_mi(geometry)[-1]
    minutes = duration_min if duration_min is not None else real  # 60 mph default
    segs = tuple(minutes * 60 / (vertices - 1) for _ in range(vertices - 1)) if durations else ()
    return RawRoute(
        geometry=geometry, distance_mi=real, duration_min=minutes, segment_durations_s=segs
    )


class TestSpacing:
    @pytest.mark.parametrize(
        ("distance", "spacing", "count"),
        [(0, 25, 1), (25, 25, 2), (26, 25, 3), (296.6, 25, 13), (100, 10, 11)],
    )
    def test_checkpoint_count(self, distance, spacing, count):
        assert checkpoint_count(distance, spacing) == count

    def test_keeps_requested_spacing_when_under_cap(self):
        assert choose_spacing(300, 10).spacing_mi == 10
        assert choose_spacing(300, 10).raised is False

    def test_exactly_at_cap_is_not_raised(self):
        # ceil(1190/10)+1 = 120
        assert choose_spacing(1190, 10).raised is False

    def test_raises_to_25_then_50(self):
        assert choose_spacing(1200, 10).spacing_mi == 25
        assert choose_spacing(2980, 25).spacing_mi == 50  # 25 mi -> 121 checkpoints

    def test_raises_beyond_allowed_values_for_huge_trips(self):
        decision = choose_spacing(7000, 50)
        assert decision.raised
        assert checkpoint_count(7000, decision.spacing_mi) <= 120


class TestMileMarks:
    def test_regular_marks_and_destination(self):
        assert mile_marks(60, 25) == [0, 25, 50, 60]

    def test_exact_multiple_has_no_duplicate(self):
        assert mile_marks(50, 25) == [0, 25, 50]

    def test_tiny_remainder_merges_into_destination(self):
        assert mile_marks(50.3, 25) == [0, 25, 50.3]

    def test_zero_length(self):
        assert mile_marks(0, 25) == [0.0]


class TestTimeline:
    def test_uses_annotations_when_aligned(self):
        route = RawRoute(
            geometry=(LatLon(0, 0), LatLon(0, 1), LatLon(0, 2)),
            distance_mi=138,
            duration_min=10,
            segment_durations_s=(100.0, 500.0),
        )
        timeline = build_timeline(route, cumulative_distances_mi(route.geometry))
        assert timeline.seconds == (0.0, 100.0, 600.0)
        assert timeline.used_fallback is False

    def test_falls_back_to_average_speed_when_misaligned(self):
        route = RawRoute(
            geometry=(LatLon(0, 0), LatLon(0, 1), LatLon(0, 2)),
            distance_mi=120,
            duration_min=120,  # 60 mph
            segment_durations_s=(1.0,),  # wrong length
        )
        timeline = build_timeline(route, [0, 60, 120])
        assert timeline.used_fallback is True
        assert timeline.seconds == pytest.approx((0, 3600, 7200))

    def test_falls_back_to_55_mph_without_duration(self):
        route = RawRoute(geometry=(LatLon(0, 0), LatLon(0, 1)), distance_mi=0, duration_min=0)
        timeline = build_timeline(route, [0, FALLBACK_SPEED_MPH])
        assert timeline.seconds == pytest.approx((0, 3600))


class TestSampleCheckpoints:
    def test_spacing_positions_and_represented_miles(self):
        route = straight_route(110)
        cps, fallback = sample_checkpoints(route, 25, DEPARTURE)
        assert fallback is False
        assert [cp.mile for cp in cps] == [0, 25, 50, 75, 100, pytest.approx(110, abs=0.1)]
        assert [round(cp.represented_mi, 1) for cp in cps] == [0, 25, 25, 25, 25, 10]
        assert sum(cp.represented_mi for cp in cps) == pytest.approx(route.distance_mi)

    def test_eta_from_annotations(self):
        route = straight_route(120, duration_min=120)  # 60 mph uniform
        cps, _ = sample_checkpoints(route, 25, DEPARTURE)
        assert cps[0].eta == DEPARTURE
        assert cps[1].eta - DEPARTURE == pytest.approx(
            timedelta(minutes=25), abs=timedelta(seconds=5)
        )
        assert cps[-1].eta - DEPARTURE == pytest.approx(
            timedelta(minutes=120), abs=timedelta(seconds=5)
        )

    def test_eta_reflects_uneven_segment_speeds(self):
        # First half slow (30 mph), second half fast (60 mph).
        geometry = (LatLon(40, -90), LatLon(40 + 30 / 69.09, -90), LatLon(40 + 60 / 69.09, -90))
        length = cumulative_distances_mi(geometry)[-1]
        route = RawRoute(
            geometry=geometry,
            distance_mi=length,
            duration_min=90,
            segment_durations_s=(3600.0, 1800.0),
        )
        cps, _ = sample_checkpoints(route, 30, DEPARTURE)
        assert [cp.eta - DEPARTURE for cp in cps] == [
            timedelta(0),
            pytest.approx(timedelta(hours=1), abs=timedelta(seconds=30)),
            pytest.approx(timedelta(hours=1.5), abs=timedelta(seconds=30)),
        ]

    def test_fallback_flag(self):
        cps, fallback = sample_checkpoints(straight_route(50, durations=False), 25, DEPARTURE)
        assert fallback is True
        assert len(cps) == 3

    def test_points_are_on_the_route(self):
        route = straight_route(100)
        cps, _ = sample_checkpoints(route, 25, DEPARTURE)
        assert cps[0].point == route.geometry[0]
        assert cps[-1].point.lat == pytest.approx(route.geometry[-1].lat)
        assert all(cp.point.lon == pytest.approx(-90) for cp in cps)

    def test_miles_are_scaled_to_provider_distance(self):
        base = straight_route(100)
        route = RawRoute(
            geometry=base.geometry,
            distance_mi=102.0,  # provider says 2% longer than the polyline
            duration_min=base.duration_min,
            segment_durations_s=base.segment_durations_s,
        )
        cps, _ = sample_checkpoints(route, 25, DEPARTURE)
        assert cps[-1].mile == 102.0

    def test_single_point_route(self):
        route = RawRoute(geometry=(LatLon(40, -90),), distance_mi=0, duration_min=0)
        cps, _ = sample_checkpoints(route, 25, DEPARTURE)
        assert len(cps) == 1
        assert cps[0].eta == DEPARTURE

    def test_empty_geometry_raises(self):
        with pytest.raises(ValueError):
            sample_checkpoints(RawRoute(geometry=(), distance_mi=0, duration_min=0), 25, DEPARTURE)
