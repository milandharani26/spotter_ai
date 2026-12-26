"""Time helpers for matching ETAs to hourly forecasts (pure)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from planner.domain.models import HourlySeries, LatLon, WeatherSample

HOUR = timedelta(hours=1)
# Open-Meteo's grid is ~1.5-11 km; 2 decimals (~0.7 mi) loses nothing and
# lets nearby checkpoints share a cache entry / request slot (D13).
COORDINATE_DECIMALS = 2


def floor_hour(moment: datetime) -> datetime:
    moment = moment.astimezone(UTC)
    return moment.replace(minute=0, second=0, microsecond=0)


def nearest_hour(moment: datetime) -> datetime:
    """Round to the nearest whole hour; exactly :30 rounds up (D7)."""
    floored = floor_hour(moment)
    return floored + HOUR if moment.astimezone(UTC) - floored >= HOUR / 2 else floored


def hour_window(start: datetime, end: datetime, *, min_hours: int = 0) -> tuple[datetime, datetime]:
    """Whole-hour window covering every nearest-hour lookup in [start, end]."""
    first = floor_hour(start)
    last = max(nearest_hour(end), first + HOUR * min_hours)
    return first, last


def round_point(point: LatLon) -> LatLon:
    return LatLon(round(point.lat, COORDINATE_DECIMALS), round(point.lon, COORDINATE_DECIMALS))


def weather_at(series: HourlySeries, eta: datetime) -> WeatherSample:
    """Hourly entry nearest to ``eta``; clamps to the series ends."""
    if not series.times:
        raise ValueError("empty forecast series")
    target = nearest_hour(eta)
    index = round((target - series.times[0]) / HOUR)
    return series.sample(max(0, min(index, len(series.times) - 1)))
