import pytest

from planner.domain.alternatives import (
    MAX_DETOUR_RATIO,
    is_duplicate,
    midpoint,
    overlap_fraction,
    select_routes,
    via_points,
)
from planner.domain.geo import haversine_mi
from planner.domain.models import LatLon, RawRoute
from tests.fakes import line_route

A, B = LatLon(40.0, -90.0), LatLon(40.0, -88.0)  # ~106 mi due east
DIRECT = line_route([A, B], label="direct")
NORTH = line_route([A, LatLon(40.6, -89.0), B], label="north")
SOUTH = line_route([A, LatLon(39.5, -89.0), B], label="south")
FAR_NORTH = line_route([A, LatLon(41.4, -89.0), B], label="far-north")


class TestMidpointAndVia:
    def test_midpoint_is_halfway_by_distance(self):
        mid = midpoint(DIRECT)
        assert haversine_mi(A, mid) == pytest.approx(haversine_mi(mid, B), rel=1e-3)

    def test_single_point_route(self):
        assert midpoint(RawRoute((A,), 0, 0)) == A

    def test_four_offsets_on_both_sides(self):
        vias = via_points(DIRECT, A, B)
        assert len(vias) == 4
        lats = [v.lat for v in vias]
        assert lats == pytest.approx([40.6, 39.4, 41.2, 38.8], abs=0.01)


class TestOverlap:
    def test_route_fully_overlaps_itself(self):
        assert overlap_fraction(DIRECT, DIRECT) == 1.0

    def test_divergent_routes_overlap_little(self):
        assert overlap_fraction(NORTH, SOUTH) < 0.2

    def test_sparse_reference_vertices_are_densified(self):
        sparse = RawRoute(geometry=(A, B), distance_mi=106, duration_min=106)
        assert overlap_fraction(DIRECT, sparse) == 1.0

    def test_empty_geometry(self):
        assert overlap_fraction(RawRoute((), 0, 0), DIRECT) == 0.0


class TestDuplicate:
    def test_same_path_similar_distance_is_duplicate(self):
        near_copy = line_route([A, B], distance_mi=DIRECT.distance_mi * 1.015)
        assert is_duplicate(near_copy, DIRECT)

    def test_same_path_but_distance_differs_more_than_2_percent(self):
        longer = line_route([A, B], distance_mi=DIRECT.distance_mi * 1.03)
        assert not is_duplicate(longer, DIRECT)

    def test_similar_distance_but_different_path(self):
        mirrored = line_route([A, LatLon(39.4, -89.0), B])
        assert not is_duplicate(mirrored, line_route([A, LatLon(40.6, -89.0), B]))

    def test_zero_distance_existing_route(self):
        assert not is_duplicate(DIRECT, RawRoute((A,), 0, 0))


class TestSelectRoutes:
    def test_no_provider_routes(self):
        assert select_routes([], [NORTH]) == []

    def test_provider_routes_kept_first(self):
        assert select_routes([DIRECT, NORTH, SOUTH], [FAR_NORTH]) == [DIRECT, NORTH, SOUTH]

    def test_fills_with_via_candidates(self):
        chosen = select_routes([DIRECT], [NORTH, SOUTH])
        # SOUTH (0.5 deg offset) is shorter than NORTH (0.6 deg), so it's picked first.
        assert SOUTH.distance_mi < NORTH.distance_mi
        assert [r.label for r in chosen] == ["direct", "south", "north"]

    def test_drops_duplicates_of_kept_routes(self):
        copy = line_route([A, B], label="copy", distance_mi=DIRECT.distance_mi * 1.01)
        chosen = select_routes([DIRECT], [copy, NORTH])
        assert [r.label for r in chosen] == ["direct", "north"]

    def test_drops_duplicate_provider_routes(self):
        copy = line_route([A, B], label="copy", distance_mi=DIRECT.distance_mi * 1.01)
        assert [r.label for r in select_routes([DIRECT, copy], [])] == ["direct"]

    def test_drops_unreasonable_detours(self):
        huge = line_route(
            [A, LatLon(43, -89), B], distance_mi=DIRECT.distance_mi * (MAX_DETOUR_RATIO + 0.1)
        )
        assert select_routes([DIRECT], [huge]) == [DIRECT]

    def test_prefers_shortest_distinct_candidate_over_wildest_detour(self):
        chosen = select_routes([DIRECT], [FAR_NORTH, NORTH], target=2)
        assert chosen[1].label == "north"

    def test_falls_back_to_most_distinct_when_none_pass_the_gate(self):
        # Both candidates hug the direct route for most of the way.
        slight_a = line_route([A, LatLon(40.03, -89.0), B], label="a", distance_mi=110)
        slight_b = line_route([A, LatLon(40.0, -89.0), B], label="b", distance_mi=109)
        chosen = select_routes([DIRECT], [slight_a, slight_b], target=2)
        assert len(chosen) == 2
        assert chosen[1].label in {"a", "b"}

    def test_respects_target(self):
        assert len(select_routes([DIRECT], [NORTH, SOUTH], target=2)) == 2
