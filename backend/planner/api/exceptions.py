"""One error envelope for every failure:

{"error": {"code": "...", "message": "...", "field"?: "...",
           "fields"?: {...}, "retry_after_s"?: 60}}
"""

from __future__ import annotations

import logging
from typing import Any

from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler

from planner.exceptions import (
    InvalidTripError,
    LocationNotFoundError,
    PlannerError,
    RouteNotFoundError,
    UpstreamError,
    UpstreamRateLimitedError,
)

logger = logging.getLogger(__name__)

# Ordered: the first matching class wins (subclasses before their bases).
_STATUS_BY_ERROR: tuple[tuple[type[PlannerError], int], ...] = (
    (InvalidTripError, status.HTTP_400_BAD_REQUEST),
    (LocationNotFoundError, status.HTTP_422_UNPROCESSABLE_ENTITY),
    (RouteNotFoundError, status.HTTP_422_UNPROCESSABLE_ENTITY),
    (UpstreamRateLimitedError, status.HTTP_503_SERVICE_UNAVAILABLE),
    (UpstreamError, status.HTTP_502_BAD_GATEWAY),
)


def _envelope(code: str, message: str, **extra: Any) -> dict[str, Any]:
    body = {"code": code, "message": message}
    body.update({k: v for k, v in extra.items() if v is not None})
    return {"error": body}


def _first_message(detail: Any) -> str:
    if isinstance(detail, dict):
        for value in detail.values():
            return _first_message(value)
    if isinstance(detail, list) and detail:
        return _first_message(detail[0])
    return str(detail)


def _planner_response(exc: PlannerError) -> Response:
    http_status = next(
        (code for cls, code in _STATUS_BY_ERROR if isinstance(exc, cls)),
        status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
    retry_after = getattr(exc, "retry_after_s", None)
    if isinstance(exc, UpstreamRateLimitedError) and retry_after is None:
        retry_after = 60
    response = Response(
        _envelope(
            exc.code, exc.message, field=getattr(exc, "field", None), retry_after_s=retry_after
        ),
        status=http_status,
    )
    if retry_after:
        response["Retry-After"] = str(retry_after)
    return response


def api_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    if isinstance(exc, PlannerError):
        if isinstance(exc, UpstreamError):
            logger.warning("upstream failure: %s (%s)", exc.message, type(exc).__name__)
        return _planner_response(exc)

    if isinstance(exc, ValidationError):
        fields = exc.detail if isinstance(exc.detail, dict) else {"non_field_errors": exc.detail}
        return Response(
            _envelope("validation_error", _first_message(exc.detail), fields=fields),
            status=status.HTTP_400_BAD_REQUEST,
        )

    response = exception_handler(exc, context)
    if response is not None and isinstance(exc, APIException):
        response.data = _envelope(exc.default_code, _first_message(exc.detail))
        return response

    logger.exception("unhandled error", exc_info=exc)
    return Response(
        _envelope("internal_error", "Something went wrong on our side. Please retry."),
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
