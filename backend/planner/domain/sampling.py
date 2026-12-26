"""Checkpoint sampling and ETA estimation along a route (pure).

See docs/03-sampling-and-eta.md and decisions D3, D6, D8, D9.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import accumulate

from planner.domain.geo import cumulative_distances_mi, lerp, lerp_point, locate
from planner.domain.models import Checkpoint, RawRoute

MAX_CHECKPOINTS_PER_ROUTE = 120
ALLOWED_SPACINGS_MI = (10, 25, 50)
FALLBACK_SPEED_MPH = 55.0
# A destination closer than this to the previous mark doesn't get its own
# extra checkpoint; the previous mark is replaced by the destination instead.
MIN_FINAL_GAP_MI = 0.5


@dataclass(frozen=True, slots=True)
class SpacingDecision:
    spacing_mi: float
    raised: bool


def checkpoint_count(distance_mi: float, spacing_mi: float) -> int:
    """Number of checkpoints (origin + every full spacing + destination)."""
    if distance_mi <= 0:
        return 1
    return math.ceil(distance_mi / spacing_mi) + 1


def choose_spacing(
    longest_route_mi: float,
    requested_mi: float,
    max_checkpoints: int = MAX_CHECKPOINTS_PER_ROUTE,
) -> SpacingDecision:
    """Keep the requested spacing unless the longest route would exceed the
    checkpoint cap; then step up through 25, 50, 75, 100, ... miles."""
    if checkpoint_count(longest_route_mi, requested_mi) <= max_checkpoints:
        return SpacingDecision(spacing_mi=requested_mi, raised=False)
    spacing = 25.0 * (math.floor(requested_mi / 25) + 1)
    while checkpoint_count(longest_route_mi, spacing) > max_checkpoints:
        spacing += 25.0
    return SpacingDecision(spacing_mi=spacing, raised=True)


@dataclass(frozen=True, slots=True)
class Timeline:
    """Seconds from departure at every polyline vertex."""

    seconds: tuple[float, ...]
    used_fallback: bool


def build_timeline(route: RawRoute, cumulative_mi: list[float]) -> Timeline:
    """Cumulative travel time per vertex.

    Prefers the provider's per-segment duration annotations. Falls back to a
    constant average speed (route distance / route duration, or 55 mph) when
    annotations are missing or don't line up with the geometry (D6).
    """
    segments = route.segment_durations_s
    if segments and len(segments) == len(route.geometry) - 1:
        return Timeline(seconds=(0.0, *accumulate(segments)), used_fallback=False)

    if route.duration_min > 0 and route.distance_mi > 0:
        speed_mph = route.distance_mi / (route.duration_min / 60)
    else:
        speed_mph = FALLBACK_SPEED_MPH
    return Timeline(
        seconds=tuple(miles / speed_mph * 3600 for miles in cumulative_mi),
        used_fallback=True,
    )


def mile_marks(total_mi: float, spacing_mi: float) -> list[float]:
    """0, s, 2s, ... and the destination, without a near-duplicate at the end."""
    if total_mi <= 0:
        return [0.0]
    marks: list[float] = []
    k = 0
    while k * spacing_mi < total_mi - MIN_FINAL_GAP_MI:
        marks.append(k * spacing_mi)
        k += 1
    marks.append(total_mi)
    return marks


def sample_checkpoints(
    route: RawRoute, spacing_mi: float, departure: datetime
) -> tuple[list[Checkpoint], bool]:
    """Place checkpoints every ``spacing_mi`` and estimate each one's ETA.

    Returns ``(checkpoints, used_eta_fallback)``.
    """
    geometry = route.geometry
    if not geometry:
        raise ValueError("route has no geometry")

    raw_cumulative = cumulative_distances_mi(geometry)
    geometric_length = raw_cumulative[-1]
    # Scale to the provider distance so the last checkpoint's mile equals the
    # route's advertised distance (D8).
    scale = (
        route.distance_mi / geometric_length
        if geometric_length > 0 and route.distance_mi > 0
        else 1.0
    )
    cumulative = [d * scale for d in raw_cumulative]
    timeline = build_timeline(route, cumulative)

    checkpoints: list[Checkpoint] = []
    previous_mile = 0.0
    for mile in mile_marks(cumulative[-1], spacing_mi):
        if len(geometry) == 1:
            point, seconds = geometry[0], 0.0
        else:
            i, t = locate(cumulative, mile)
            point = lerp_point(geometry[i], geometry[i + 1], t)
            seconds = lerp(timeline.seconds[i], timeline.seconds[i + 1], t)
        checkpoints.append(
            Checkpoint(
                point=point,
                mile=round(mile, 1),
                eta=departure + timedelta(seconds=seconds),
                represented_mi=mile - previous_mile,  # D3: origin represents 0
            )
        )
        previous_mile = mile
    return checkpoints, timeline.used_fallback
