"""Domain objects -> JSON-ready dicts (the public API contract, docs/06-api.md)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from planner.application.heatmap_service import Heatmap
from planner.domain.models import AssessedCheckpoint, AssessedRoute, BoundingBox, Place, TripPlan

GEOMETRY_DECIMALS = 5  # ~1 m; trims the payload by about a third


def iso_utc(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _place(place: Place) -> dict[str, Any]:
    return {"name": place.name, "lat": place.point.lat, "lon": place.point.lon}


def _bbox(box: BoundingBox) -> dict[str, float]:
    return {
        "south": round(box.south, 4),
        "west": round(box.west, 4),
        "north": round(box.north, 4),
        "east": round(box.east, 4),
    }


def _checkpoint(cp: AssessedCheckpoint) -> dict[str, Any]:
    return {
        "lat": round(cp.checkpoint.point.lat, 5),
        "lon": round(cp.checkpoint.point.lon, 5),
        "mile": cp.checkpoint.mile,
        "eta": iso_utc(cp.checkpoint.eta),
        "wind_mph": cp.weather.wind_mph,
        "rain_in_hr": cp.weather.rain_in_hr,
        "snow_in_hr": cp.weather.snow_in_hr,
        "risk": cp.risk.level.label,
        "score": int(cp.risk.level),
        "reason": cp.risk.reason,
    }


def _route(route: AssessedRoute) -> dict[str, Any]:
    summary = route.summary
    return {
        "id": route.id,
        "label": route.route.label,
        "distance_mi": round(route.route.distance_mi, 1),
        "duration_min": round(route.route.duration_min),
        "geometry": [
            [round(p.lat, GEOMETRY_DECIMALS), round(p.lon, GEOMETRY_DECIMALS)]
            for p in route.route.geometry
        ],
        "checkpoints": [_checkpoint(cp) for cp in route.checkpoints],
        "summary": {
            "severe_mi": summary.severe_mi,
            "high_mi": summary.high_mi,
            "no_travel_mi": summary.no_travel_mi,
            "avg_risk": summary.avg_risk,
            "worst": summary.worst.label,
        },
    }


def present_plan(plan: TripPlan) -> dict[str, Any]:
    return {
        "origin": _place(plan.origin),
        "destination": _place(plan.destination),
        "departure": iso_utc(plan.departure),
        "load_lb": plan.load_lb,
        "spacing_mi": plan.spacing_mi,
        "routes": [_route(r) for r in plan.routes],
        "recommended_route_id": plan.recommendation.route_id,
        "recommendation_reason": plan.recommendation.reason,
        "all_routes_unsafe": plan.recommendation.all_routes_unsafe,
        "notices": list(plan.notices),
        "corridor": _bbox(plan.corridor),
    }


def present_heatmap(heatmap: Heatmap) -> dict[str, Any]:
    return {
        "hours": [iso_utc(h) for h in heatmap.hours],
        "points": [
            {"lat": p.point.lat, "lon": p.point.lon, "scores": list(p.scores)}
            for p in heatmap.points
        ],
    }
