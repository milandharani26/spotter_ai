"""Application errors.

Each error carries a stable machine-readable ``code`` and a user-facing
``message``. The API layer maps classes to HTTP statuses; nothing below the
API knows about HTTP.
"""

from __future__ import annotations


class PlannerError(Exception):
    code = "planner_error"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class InvalidTripError(PlannerError):
    """The request is well-formed but can't be planned (e.g. past departure)."""

    code = "invalid_trip"

    def __init__(self, message: str, field: str | None = None) -> None:
        super().__init__(message)
        self.field = field


class LocationNotFoundError(PlannerError):
    code = "location_not_found"

    def __init__(self, query: str, field: str | None = None) -> None:
        super().__init__(
            f"Couldn't find “{query}”. Try a city name like “Chicago, IL” "
            "or coordinates like “41.85, -87.65”."
        )
        self.query = query
        self.field = field


class RouteNotFoundError(PlannerError):
    code = "route_not_found"

    def __init__(self, message: str = "No drivable route was found between these places.") -> None:
        super().__init__(message)


class UpstreamError(PlannerError):
    """An external API failed. ``service`` names it for the message."""

    code = "upstream_unavailable"

    def __init__(self, service: str, message: str | None = None) -> None:
        super().__init__(
            message or f"The {service} service is unavailable right now. Please retry shortly."
        )
        self.service = service


class UpstreamRateLimitedError(UpstreamError):
    code = "upstream_rate_limited"

    def __init__(self, service: str, retry_after_s: int | None = None) -> None:
        wait = f"about {retry_after_s} s" if retry_after_s else "a minute"
        super().__init__(
            service,
            f"The {service} service is rate-limiting requests. Please retry in {wait}.",
        )
        self.retry_after_s = retry_after_s


class UpstreamBadResponseError(UpstreamError):
    code = "upstream_bad_response"

    def __init__(self, service: str, detail: str) -> None:
        super().__init__(service, f"The {service} service returned an unexpected response.")
        self.detail = detail
