"""Domain value objects.

Plain frozen dataclasses with no framework dependencies, so every module in
``planner.domain`` stays pure and trivially testable.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import IntEnum


class RiskLevel(IntEnum):
    """Risk levels; the integer value *is* the spec's risk score."""

    LOW = 1
    MODERATE = 2
    HIGH = 3
    SEVERE = 4
    NO_TRAVEL = 5

    @property
    def label(self) -> str:
        return _RISK_LABELS[self]


_RISK_LABELS = {
    RiskLevel.LOW: "Low",
    RiskLevel.MODERATE: "Moderate",
    RiskLevel.HIGH: "High",
    RiskLevel.SEVERE: "Severe",
    RiskLevel.NO_TRAVEL: "No Travel",
}


@dataclass(frozen=True, slots=True)
class LatLon:
    lat: float
    lon: float


@dataclass(frozen=True, slots=True)
class Place:
    """A geocoded location."""

    name: str
    point: LatLon
    timezone: str | None = None


@dataclass(frozen=True, slots=True)
class WeatherSample:
    """Hourly conditions in imperial units."""

    wind_mph: float
    rain_in_hr: float
    snow_in_hr: float


@dataclass(frozen=True, slots=True)
class HourlySeries:
    """Hourly forecast for one location. ``times`` are UTC, aligned with values."""

    times: tuple[datetime, ...]
    wind_mph: tuple[float, ...]
    rain_in_hr: tuple[float, ...]
    snow_in_hr: tuple[float, ...]

    def sample(self, index: int) -> WeatherSample:
        return WeatherSample(
            wind_mph=self.wind_mph[index],
            rain_in_hr=self.rain_in_hr[index],
            snow_in_hr=self.snow_in_hr[index],
        )


@dataclass(frozen=True, slots=True)
class RiskAssessment:
    level: RiskLevel
    reason: str


@dataclass(frozen=True, slots=True)
class RawRoute:
    """A route as returned by the routing provider.

    ``segment_durations_s`` has ``len(geometry) - 1`` entries when the provider
    supplied per-segment annotations, and is empty otherwise; in that case ETA
    falls back to a constant average speed.
    """

    geometry: tuple[LatLon, ...]
    distance_mi: float
    duration_min: float
    segment_durations_s: tuple[float, ...] = ()
    label: str = ""


@dataclass(frozen=True, slots=True)
class Checkpoint:
    point: LatLon
    mile: float
    eta: datetime
    represented_mi: float


@dataclass(frozen=True, slots=True)
class AssessedCheckpoint:
    checkpoint: Checkpoint
    weather: WeatherSample
    risk: RiskAssessment


@dataclass(frozen=True, slots=True)
class RouteSummary:
    severe_mi: float
    high_mi: float
    avg_risk: float
    worst: RiskLevel
    no_travel_mi: float = 0.0

    @property
    def has_no_travel(self) -> bool:
        return self.worst is RiskLevel.NO_TRAVEL


@dataclass(frozen=True, slots=True)
class AssessedRoute:
    id: int
    route: RawRoute
    checkpoints: tuple[AssessedCheckpoint, ...]
    summary: RouteSummary


@dataclass(frozen=True, slots=True)
class Recommendation:
    route_id: int
    reason: str
    all_routes_unsafe: bool = False


@dataclass(frozen=True, slots=True)
class BoundingBox:
    south: float
    west: float
    north: float
    east: float

    def padded(self, degrees: float) -> BoundingBox:
        return BoundingBox(
            south=max(-90.0, self.south - degrees),
            west=max(-180.0, self.west - degrees),
            north=min(90.0, self.north + degrees),
            east=min(180.0, self.east + degrees),
        )


@dataclass(frozen=True, slots=True)
class TripPlan:
    origin: Place
    destination: Place
    departure: datetime
    load_lb: float
    routes: tuple[AssessedRoute, ...]
    recommendation: Recommendation
    spacing_mi: float
    corridor: BoundingBox
    notices: tuple[str, ...] = field(default_factory=tuple)
