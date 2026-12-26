"""Use case: 0-48 h risk grid over the route corridor.

The client fetches this once and moves its slider through ``scores``
locally, so dragging the slider makes no network requests.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from planner.application.ports import Clock, WeatherProvider
from planner.application.validation import forecast_horizon_end, validate_departure
from planner.domain.forecast import HOUR, floor_hour, weather_at
from planner.domain.heatmap import HEATMAP_HOURS, grid_points
from planner.domain.models import BoundingBox, LatLon
from planner.domain.risk import assess
from planner.exceptions import InvalidTripError

MAX_SPAN_DEG = 40.0


@dataclass(frozen=True, slots=True)
class HeatmapRequest:
    corridor: BoundingBox
    departure: datetime
    load_lb: float


@dataclass(frozen=True, slots=True)
class HeatmapPoint:
    point: LatLon
    scores: tuple[int, ...]  # risk score (1-5) per hour


@dataclass(frozen=True, slots=True)
class Heatmap:
    hours: tuple[datetime, ...]
    points: tuple[HeatmapPoint, ...]


def validate_corridor(box: BoundingBox) -> None:
    if not (-90 <= box.south < box.north <= 90 and -180 <= box.west < box.east <= 180):
        raise InvalidTripError("Corridor bounds are invalid.", field="corridor")
    if box.north - box.south > MAX_SPAN_DEG or box.east - box.west > MAX_SPAN_DEG:
        raise InvalidTripError(
            f"Corridor is too large (max {MAX_SPAN_DEG:g}° per side).", field="corridor"
        )


class HeatmapService:
    def __init__(self, weather: WeatherProvider, clock: Clock) -> None:
        self._weather = weather
        self._clock = clock

    def build(self, request: HeatmapRequest) -> Heatmap:
        now = self._clock.now()
        validate_departure(request.departure, now)
        validate_corridor(request.corridor)

        start = floor_hour(request.departure)
        end = min(start + HOUR * HEATMAP_HOURS, forecast_horizon_end(now))
        hours = tuple(start + HOUR * h for h in range(int((end - start) / HOUR) + 1))

        points = grid_points(request.corridor)
        series = self._weather.hourly(points, start, end)  # ONE batched call
        return Heatmap(
            hours=hours,
            points=tuple(
                HeatmapPoint(
                    point=point,
                    scores=tuple(
                        int(assess(weather_at(s, hour), request.load_lb).level) for hour in hours
                    ),
                )
                for point, s in zip(points, series, strict=True)
            ),
        )
