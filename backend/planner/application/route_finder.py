"""Find up to three distinct routes, using via-waypoints when OSRM returns
fewer (see planner.domain.alternatives and D12)."""

from __future__ import annotations

import logging
from dataclasses import replace

from planner.application.ports import Router
from planner.domain.alternatives import TARGET_ROUTE_COUNT, midpoint, select_routes, via_points
from planner.domain.geo import compass_direction
from planner.domain.models import LatLon, RawRoute
from planner.exceptions import RouteNotFoundError, UpstreamError, UpstreamRateLimitedError

logger = logging.getLogger(__name__)


class RouteFinder:
    def __init__(self, router: Router, target: int = TARGET_ROUTE_COUNT) -> None:
        self._router = router
        self._target = target

    @property
    def target(self) -> int:
        """How many routes this finder tries to return."""
        return self._target

    def find(self, origin: LatLon, destination: LatLon) -> list[RawRoute]:
        provider = self._router.route([origin, destination], alternatives=self._target)
        if not provider:
            raise RouteNotFoundError()
        provider = [
            replace(r, label="Fastest" if i == 0 else "Alternative") for i, r in enumerate(provider)
        ]
        if len(provider) >= self._target:
            return select_routes(provider, [], self._target)
        return select_routes(provider, self._via_candidates(provider[0], origin, destination))

    def _via_candidates(
        self, primary: RawRoute, origin: LatLon, destination: LatLon
    ) -> list[RawRoute]:
        anchor = midpoint(primary)
        candidates: list[RawRoute] = []
        # Sequential on purpose: the public OSRM server asks for ~1 req/s and
        # results are cached, so parallelism buys little and risks 429s.
        for via in via_points(primary, origin, destination):
            try:
                routes = self._router.route([origin, via, destination])
            except RouteNotFoundError:
                continue  # via-point landed somewhere unroutable (e.g. a lake)
            except UpstreamRateLimitedError:
                logger.warning("routing rate-limited while generating alternatives; stopping")
                break
            except UpstreamError as exc:
                logger.warning("via-route failed, skipping: %s", exc)
                continue
            if routes:
                label = f"Corridor to the {compass_direction(anchor, via)}"
                candidates.append(replace(routes[0], label=label))
        return candidates
