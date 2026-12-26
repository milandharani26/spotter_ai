"""Corridor weather grid (pure)."""

from __future__ import annotations

import math

from planner.domain.models import BoundingBox, LatLon

GRID_LONG_SIDE = 12
GRID_SHORT_SIDE = 8  # 12 x 8 = 96 points (spec maximum)
CORRIDOR_PADDING_DEG = 0.5
HEATMAP_HOURS = 48


def grid_shape(box: BoundingBox) -> tuple[int, int]:
    """(rows, cols) with the long side of the grid along the box's longer
    *ground* dimension."""
    mid_lat = math.radians((box.north + box.south) / 2)
    width = (box.east - box.west) * math.cos(mid_lat)
    height = box.north - box.south
    if width >= height:
        return GRID_SHORT_SIDE, GRID_LONG_SIDE
    return GRID_LONG_SIDE, GRID_SHORT_SIDE


def grid_points(box: BoundingBox) -> list[LatLon]:
    """Cell-centre points, row by row from south-west."""
    rows, cols = grid_shape(box)
    dlat = (box.north - box.south) / rows
    dlon = (box.east - box.west) / cols
    return [
        LatLon(
            lat=round(box.south + dlat * (r + 0.5), 4),
            lon=round(box.west + dlon * (c + 0.5), 4),
        )
        for r in range(rows)
        for c in range(cols)
    ]
