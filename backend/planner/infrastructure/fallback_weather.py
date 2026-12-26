"""Try the primary weather provider, then a fallback if it is unavailable."""

from __future__ import annotations

import logging
from collections.abc import Sequence
from datetime import datetime

from planner.application.ports import WeatherProvider
from planner.domain.models import HourlySeries, LatLon
from planner.exceptions import UpstreamError

logger = logging.getLogger(__name__)


class FallbackWeatherProvider:
    def __init__(self, primary: WeatherProvider, fallback: WeatherProvider) -> None:
        self._primary = primary
        self._fallback = fallback

    def hourly(
        self, points: Sequence[LatLon], start: datetime, end: datetime
    ) -> list[HourlySeries]:
        try:
            return self._primary.hourly(points, start, end)
        except UpstreamError as exc:
            logger.warning(
                "primary weather failed (%s); using fallback provider",
                exc.message,
            )
            return self._fallback.hourly(points, start, end)
