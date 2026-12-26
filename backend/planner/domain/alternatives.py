"""Choosing up to three distinct route alternatives (pure).

OSRM's public server usually returns only 1-2 routes even with
``alternatives=3``. The fallback (spec + D12):

1. Take the primary route's midpoint (by distance).
2. Offset it perpendicular to the origin->destination line by +/-0.6 and
   +/-1.2 degrees to get via-waypoints; the caller routes origin->via->dest.
3. Drop candidates that are unreasonable detours, or that duplicate an
   already-kept route (distance within 2% AND geometry overlaps).
4. Keep the provider's own routes first, then fill up to three with the
   shortest candidates that are meaningfully distinct (see ``_pick_next``).
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Iterable, Sequence

from planner.domain.geo import cumulative_distances_mi, lerp_point, locate, offset_perpendicular
from planner.domain.models import LatLon, RawRoute

VIA_OFFSETS_DEG: tuple[float, ...] = (0.6, -0.6, 1.2, -1.2)
DUPLICATE_DISTANCE_TOLERANCE = 0.02
DUPLICATE_OVERLAP_THRESHOLD = 0.8
MAX_DETOUR_RATIO = 1.5
# A candidate sharing less than this fraction with every kept route counts as distinct.
DISTINCT_OVERLAP_MAX = 0.8
OVERLAP_CELL_DEG = 0.02  # ~1.4 mi grid cell for overlap tests
OVERLAP_SAMPLES = 200
TARGET_ROUTE_COUNT = 3


def midpoint(route: RawRoute) -> LatLon:
    """Point halfway along the route by distance."""
    cumulative = cumulative_distances_mi(route.geometry)
    if len(cumulative) < 2:
        return route.geometry[0]
    i, t = locate(cumulative, cumulative[-1] / 2)
    return lerp_point(route.geometry[i], route.geometry[i + 1], t)


def via_points(
    primary: RawRoute,
    origin: LatLon,
    destination: LatLon,
    offsets_deg: Sequence[float] = VIA_OFFSETS_DEG,
) -> list[LatLon]:
    anchor = midpoint(primary)
    return [offset_perpendicular(anchor, origin, destination, d) for d in offsets_deg]


# --- overlap ---------------------------------------------------------------


def _cell(point: LatLon, size: float) -> tuple[int, int]:
    return math.floor(point.lat / size), math.floor(point.lon / size)


def _occupied_cells(route: RawRoute, size: float) -> set[tuple[int, int]]:
    """Grid cells touched by the polyline (segments densified so long
    straight interstate segments leave no gaps)."""
    cells: set[tuple[int, int]] = set()
    geometry = route.geometry
    for a, b in itertools.pairwise(geometry):
        span = max(abs(b.lat - a.lat), abs(b.lon - a.lon))
        steps = max(1, math.ceil(span / (size / 2)))
        for k in range(steps + 1):
            cells.add(_cell(lerp_point(a, b, k / steps), size))
    if len(geometry) == 1:
        cells.add(_cell(geometry[0], size))
    return cells


def _samples(route: RawRoute, count: int) -> list[LatLon]:
    geometry = route.geometry
    if len(geometry) <= count:
        return list(geometry)
    step = (len(geometry) - 1) / (count - 1)
    return [geometry[round(i * step)] for i in range(count)]


def overlap_fraction(route: RawRoute, other: RawRoute, cell_deg: float = OVERLAP_CELL_DEG) -> float:
    """Share of ``route``'s sampled points that lie on/next to ``other``."""
    if not route.geometry or not other.geometry:
        return 0.0
    cells = _occupied_cells(other, cell_deg)
    samples = _samples(route, OVERLAP_SAMPLES)
    hits = 0
    for point in samples:
        row, col = _cell(point, cell_deg)
        if any((row + dr, col + dc) in cells for dr in (-1, 0, 1) for dc in (-1, 0, 1)):
            hits += 1
    return hits / len(samples)


def is_duplicate(candidate: RawRoute, existing: RawRoute) -> bool:
    if existing.distance_mi <= 0:
        return False
    distance_close = (
        abs(candidate.distance_mi - existing.distance_mi) / existing.distance_mi
        <= DUPLICATE_DISTANCE_TOLERANCE
    )
    return distance_close and overlap_fraction(candidate, existing) >= DUPLICATE_OVERLAP_THRESHOLD


# --- selection --------------------------------------------------------------


def select_routes(
    provider_routes: Sequence[RawRoute],
    via_candidates: Iterable[RawRoute],
    target: int = TARGET_ROUTE_COUNT,
) -> list[RawRoute]:
    """Provider routes first, then the most distinct via-candidates."""
    if not provider_routes:
        return []
    kept: list[RawRoute] = []
    for route in provider_routes:
        if len(kept) < target and not any(is_duplicate(route, k) for k in kept):
            kept.append(route)

    primary_distance = kept[0].distance_mi
    pool = [
        c
        for c in via_candidates
        if primary_distance <= 0 or c.distance_mi <= primary_distance * MAX_DETOUR_RATIO
    ]
    while len(kept) < target:
        pool = [c for c in pool if not any(is_duplicate(c, k) for k in kept)]
        if not pool:
            break
        best = _pick_next(pool, kept)
        kept.append(best)
        pool.remove(best)
    return kept


def _pick_next(pool: Sequence[RawRoute], kept: Sequence[RawRoute]) -> RawRoute:
    """Shortest candidate that is meaningfully distinct from every kept route.

    Pure "most distinct" (minimum overlap) systematically picks the wildest
    detour: for Chicago -> St. Louis it chose a +35 % route (398.6 mi, overlap
    0.14) over a +8 % one (318.6 mi, overlap 0.60). Distinctness is therefore
    a gate, and distance decides among routes that pass it. If none pass,
    fall back to the most distinct (D12).
    """
    max_overlap = {id(c): max(overlap_fraction(c, k) for k in kept) for c in pool}
    distinct = [c for c in pool if max_overlap[id(c)] < DISTINCT_OVERLAP_MAX]
    if distinct:
        return min(distinct, key=lambda c: c.distance_mi)
    return min(pool, key=lambda c: (max_overlap[id(c)], c.distance_mi))
