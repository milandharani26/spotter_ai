"""Departure-time rules shared by both use cases (D11)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from planner.exceptions import InvalidTripError

PAST_GRACE = timedelta(minutes=15)
MAX_LEAD_TIME = timedelta(days=13)
FORECAST_DAYS = 16


def forecast_horizon_end(now: datetime) -> datetime:
    """Last hourly slot Open-Meteo serves: 16 days counted from today 00:00 UTC."""
    today = now.astimezone(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    return today + timedelta(days=FORECAST_DAYS) - timedelta(hours=1)


def validate_departure(departure: datetime, now: datetime) -> None:
    if departure.tzinfo is None:
        raise InvalidTripError("Departure must include a timezone.", field="departure")
    if departure < now - PAST_GRACE:
        raise InvalidTripError("Departure time is in the past.", field="departure")
    if departure > now + MAX_LEAD_TIME:
        days = MAX_LEAD_TIME.days
        raise InvalidTripError(
            f"Departure must be within the next {days} days (forecast horizon).",
            field="departure",
        )
