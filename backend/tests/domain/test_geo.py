import math

import pytest

from planner.domain.geo import (
    bounding_box,
    cumulative_distances_mi,
    haversine_mi,
    locate,
    offset_perpendicular,
)
from planner.domain.models import BoundingBox, LatLon

CHICAGO = LatLon(41.85003, -87.65005)
ST_LOUIS = LatLon(38.62727, -90.19789)


class TestHaversine:
    def test_zero_distance(self):
        assert haversine_mi(CHICAGO, CHICAGO) == 0

    def test_one_degree_of_latitude_is_about_69_miles(self):
        assert haversine_mi(LatLon(0, 0), LatLon(1, 0)) == pytest.approx(69.09, abs=0.05)

    def test_chicago_to_st_louis_straight_line(self):
        # Equirectangular cross-check: 3.765 deg * 69.09 mi = ~260.1 mi.
        assert haversine_mi(CHICAGO, ST_LOUIS) == pytest.approx(260.1, abs=0.5)

    def test_symmetric(self):
        assert haversine_mi(CHICAGO, ST_LOUIS) == pytest.approx(haversine_mi(ST_LOUIS, CHICAGO))


class TestCumulative:
    def test_empty(self):
        assert cumulative_distances_mi([]) == []

    def test_monotonic_and_starts_at_zero(self):
        pts = [LatLon(0, 0), LatLon(0, 1), LatLon(0, 2)]
        cum = cumulative_distances_mi(pts)
        assert cum[0] == 0
        assert cum[1] == pytest.approx(cum[2] / 2)


class TestLocate:
    @pytest.mark.parametrize(
        ("target", "expected"),
        [
            (-5, (0, 0.0)),
            (0, (0, 0.0)),
            (5, (0, 0.5)),
            (10, (1, 0.0)),
            (25, (1, 0.5)),
            (99, (1, 1.0)),
        ],
    )
    def test_segments(self, target, expected):
        assert locate([0, 10, 40], target) == (expected[0], pytest.approx(expected[1]))

    def test_zero_length_segment(self):
        assert locate([0, 10, 10, 20], 10)[1] in (0.0, 1.0)

    def test_single_vertex(self):
        assert locate([0], 3) == (0, 0.0)


class TestBoundingBox:
    def test_bbox_and_padding(self):
        box = bounding_box([CHICAGO, ST_LOUIS])
        assert box == BoundingBox(ST_LOUIS.lat, ST_LOUIS.lon, CHICAGO.lat, CHICAGO.lon)
        padded = box.padded(0.5)
        assert padded.south == pytest.approx(ST_LOUIS.lat - 0.5)
        assert padded.east == pytest.approx(CHICAGO.lon + 0.5)

    def test_padding_is_clamped(self):
        assert BoundingBox(-89.9, -179.9, 89.9, 179.9).padded(1) == BoundingBox(-90, -180, 90, 180)

    def test_empty_raises(self):
        with pytest.raises(ValueError):
            bounding_box([])


class TestOffsetPerpendicular:
    def test_northbound_left_is_west(self):
        moved = offset_perpendicular(LatLon(40, -90), LatLon(39, -90), LatLon(41, -90), 0.6)
        assert moved.lat == pytest.approx(40)
        assert moved.lon < -90
        # 0.6 "latitude degrees" of ground distance -> ~41 mi
        assert haversine_mi(LatLon(40, -90), moved) == pytest.approx(0.6 * 69.09, rel=0.01)

    def test_eastbound_left_is_north(self):
        moved = offset_perpendicular(LatLon(40, -90), LatLon(40, -91), LatLon(40, -89), 1.2)
        assert moved.lat == pytest.approx(41.2)
        assert moved.lon == pytest.approx(-90)

    def test_negative_offset_goes_right(self):
        moved = offset_perpendicular(LatLon(40, -90), LatLon(40, -91), LatLon(40, -89), -0.6)
        assert moved.lat == pytest.approx(39.4)

    def test_degenerate_direction_returns_anchor(self):
        anchor = LatLon(40, -90)
        assert offset_perpendicular(anchor, anchor, anchor, 1) == anchor

    def test_diagonal_offset_is_perpendicular(self):
        start, end, anchor = CHICAGO, ST_LOUIS, LatLon(40.2, -88.9)
        moved = offset_perpendicular(anchor, start, end, 0.6)
        cos_lat = math.cos(math.radians(anchor.lat))
        travel = ((end.lon - start.lon) * cos_lat, end.lat - start.lat)
        shift = ((moved.lon - anchor.lon) * cos_lat, moved.lat - anchor.lat)
        assert travel[0] * shift[0] + travel[1] * shift[1] == pytest.approx(0, abs=1e-9)
