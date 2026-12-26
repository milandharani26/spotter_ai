"""Spherical geometry helpers (pure)."""

from __future__ import annotations

import itertools
import math
from bisect import bisect_right
from collections.abc import Sequence

from planner.domain.models import BoundingBox, LatLon

EARTH_RADIUS_MI = 3958.7613


def haversine_mi(a: LatLon, b: LatLon) -> float:
    """Great-circle distance in miles."""
    lat1, lat2 = math.radians(a.lat), math.radians(b.lat)
    dlat = lat2 - lat1
    dlon = math.radians(b.lon - a.lon)
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_MI * math.asin(min(1.0, math.sqrt(h)))


def cumulative_distances_mi(points: Sequence[LatLon]) -> list[float]:
    """Distance from the first point to every vertex, along the polyline."""
    if not points:
        return []
    total = 0.0
    result = [0.0]
    for prev, cur in itertools.pairwise(points):
        total += haversine_mi(prev, cur)
        result.append(total)
    return result


def locate(cumulative: Sequence[float], target: float) -> tuple[int, float]:
    """Find the segment containing ``target`` along a cumulative sequence.

    Returns ``(i, t)`` so that the target lies between vertex ``i`` and
    ``i + 1`` at fraction ``t`` (0..1). Targets outside the range clamp to the
    ends. Works for any monotonic cumulative series (distance or time).
    """
    if len(cumulative) < 2:
        return 0, 0.0
    if target <= cumulative[0]:
        return 0, 0.0
    if target >= cumulative[-1]:
        return len(cumulative) - 2, 1.0
    i = bisect_right(cumulative, target) - 1
    i = min(i, len(cumulative) - 2)
    span = cumulative[i + 1] - cumulative[i]
    t = 0.0 if span <= 0 else (target - cumulative[i]) / span
    return i, t


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def lerp_point(a: LatLon, b: LatLon, t: float) -> LatLon:
    # Linear interpolation is accurate enough for polyline segments that
    # are tens of metres long (OSRM overview=full).
    return LatLon(lat=lerp(a.lat, b.lat, t), lon=lerp(a.lon, b.lon, t))


def bounding_box(points: Sequence[LatLon]) -> BoundingBox:
    if not points:
        raise ValueError("bounding_box() needs at least one point")
    lats = [p.lat for p in points]
    lons = [p.lon for p in points]
    return BoundingBox(south=min(lats), west=min(lons), north=max(lats), east=max(lons))


def offset_perpendicular(anchor: LatLon, start: LatLon, end: LatLon, offset_deg: float) -> LatLon:
    """Move ``anchor`` sideways relative to the ``start -> end`` direction.

    ``offset_deg`` is measured in degrees of latitude (~69 mi per degree);
    longitude is scaled by cos(latitude) so the offset is roughly the same
    ground distance in every direction. Positive values go left of travel.
    """
    cos_lat = math.cos(math.radians(anchor.lat)) or 1e-9
    # Work in a local plane where both axes are "latitude-degree" units.
    dx = (end.lon - start.lon) * cos_lat
    dy = end.lat - start.lat
    length = math.hypot(dx, dy)
    if length == 0:
        return anchor
    # Left-hand normal of (dx, dy) is (-dy, dx).
    nx, ny = -dy / length, dx / length
    return LatLon(lat=anchor.lat + ny * offset_deg, lon=anchor.lon + nx * offset_deg / cos_lat)


_COMPASS = ("north", "northeast", "east", "southeast", "south", "southwest", "west", "northwest")


def compass_direction(origin: LatLon, target: LatLon) -> str:
    """8-point compass direction from ``origin`` to ``target`` (local plane)."""
    dx = (target.lon - origin.lon) * math.cos(math.radians(origin.lat))
    dy = target.lat - origin.lat
    bearing = math.degrees(math.atan2(dx, dy)) % 360
    return _COMPASS[round(bearing / 45) % 8]
