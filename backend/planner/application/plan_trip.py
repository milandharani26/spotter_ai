"""Use case: plan a trip — routes, checkpoint weather at ETA, risk, recommendation."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime

from planner.application.ports import Clock, Geocoder, WeatherProvider
from planner.application.route_finder import RouteFinder
from planner.application.validation import forecast_horizon_end, validate_departure
from planner.domain.forecast import hour_window, weather_at
from planner.domain.geo import bounding_box, haversine_mi
from planner.domain.heatmap import CORRIDOR_PADDING_DEG
from planner.domain.models import (
    AssessedCheckpoint,
    AssessedRoute,
    Checkpoint,
    HourlySeries,
    Place,
    RawRoute,
    TripPlan,
)
from planner.domain.recommendation import ALL_UNSAFE_NOTICE, recommend, summarize
from planner.domain.risk import assess
from planner.domain.sampling import MAX_CHECKPOINTS_PER_ROUTE, choose_spacing, sample_checkpoints
from planner.exceptions import InvalidTripError, LocationNotFoundError

MIN_TRIP_MI = 1.0


@dataclass(frozen=True, slots=True)
class PlanRequest:
    origin: str
    destination: str
    departure: datetime
    load_lb: float
    spacing_mi: float


class PlanTripService:
    def __init__(
        self,
        geocoder: Geocoder,
        route_finder: RouteFinder,
        weather: WeatherProvider,
        clock: Clock,
    ) -> None:
        self._geocoder = geocoder
        self._route_finder = route_finder
        self._weather = weather
        self._clock = clock

    def plan(self, request: PlanRequest) -> TripPlan:
        now = self._clock.now()
        validate_departure(request.departure, now)

        origin = self._geocode(request.origin, field="origin")
        destination = self._geocode(request.destination, field="destination")
        if haversine_mi(origin.point, destination.point) < MIN_TRIP_MI:
            raise InvalidTripError(
                "Origin and destination are the same place.", field="destination"
            )

        raw_routes = self._route_finder.find(origin.point, destination.point)
        spacing = choose_spacing(max(r.distance_mi for r in raw_routes), request.spacing_mi)

        sampled: list[tuple[RawRoute, list[Checkpoint]]] = []
        used_fallback = False
        for route in raw_routes:
            checkpoints, fallback = sample_checkpoints(route, spacing.spacing_mi, request.departure)
            sampled.append((route, checkpoints))
            used_fallback = used_fallback or fallback

        last_eta = max(cp.eta for _, cps in sampled for cp in cps)
        if last_eta > forecast_horizon_end(now):
            raise InvalidTripError(
                "Arrival would fall beyond the 16-day forecast. Choose an earlier departure.",
                field="departure",
            )

        # ONE batched weather call for every checkpoint of every route.
        start, end = hour_window(request.departure, last_eta)
        all_points = [cp.point for _, cps in sampled for cp in cps]
        series = iter(self._weather.hourly(all_points, start, end))

        assessed_routes = tuple(
            self._assess_route(i, route, cps, series, request.load_lb)
            for i, (route, cps) in enumerate(sampled)
        )
        recommendation = recommend(assessed_routes)

        geometry = [p for route in raw_routes for p in route.geometry]
        notices = self._notices(
            len(raw_routes),
            self._route_finder.target,
            spacing.raised,
            spacing.spacing_mi,
            used_fallback,
            recommendation.all_routes_unsafe,
        )
        return TripPlan(
            origin=origin,
            destination=destination,
            departure=request.departure,
            load_lb=request.load_lb,
            routes=assessed_routes,
            recommendation=recommendation,
            spacing_mi=spacing.spacing_mi,
            corridor=bounding_box(geometry).padded(CORRIDOR_PADDING_DEG),
            notices=notices,
        )

    def _geocode(self, query: str, *, field: str) -> Place:
        try:
            return self._geocoder.geocode(query)
        except LocationNotFoundError as exc:
            raise LocationNotFoundError(query, field=field) from exc

    @staticmethod
    def _assess_route(
        route_id: int,
        route: RawRoute,
        checkpoints: list[Checkpoint],
        series: Iterator[HourlySeries],
        load_lb: float,
    ) -> AssessedRoute:
        assessed = []
        for cp in checkpoints:
            weather = weather_at(next(series), cp.eta)
            assessed.append(
                AssessedCheckpoint(checkpoint=cp, weather=weather, risk=assess(weather, load_lb))
            )
        return AssessedRoute(
            id=route_id, route=route, checkpoints=tuple(assessed), summary=summarize(assessed)
        )

    @staticmethod
    def _notices(
        route_count: int,
        target_count: int,
        spacing_raised: bool,
        spacing_mi: float,
        used_fallback: bool,
        all_unsafe: bool,
    ) -> tuple[str, ...]:
        notices: list[str] = []
        if all_unsafe:
            notices.append(ALL_UNSAFE_NOTICE)
        if route_count < target_count:
            plural = "route" if route_count == 1 else "routes"
            notices.append(f"Only {route_count} distinct {plural} found for this trip.")
        if spacing_raised:
            notices.append(
                f"Checkpoint spacing raised to {spacing_mi:g} mi to keep each route under "
                f"{MAX_CHECKPOINTS_PER_ROUTE} checkpoints."
            )
        if used_fallback:
            notices.append(
                "Some ETAs use a constant average speed because segment timings were unavailable."
            )
        return tuple(notices)
