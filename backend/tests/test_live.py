"""End-to-end smoke test against the real public APIs.

Skipped by default (network-dependent). Run with:  pytest -m live
"""

from datetime import UTC, datetime, timedelta

import pytest

from planner.application import container
from planner.application.heatmap_service import HeatmapRequest
from planner.application.plan_trip import PlanRequest

pytestmark = [pytest.mark.live, pytest.mark.django_db]


def test_chicago_to_st_louis():
    departure = (datetime.now(UTC) + timedelta(hours=2)).replace(minute=0, second=0, microsecond=0)
    plan = container.plan_trip_service().plan(
        PlanRequest("Chicago, IL", "St. Louis, MO", departure, 45_000, 25)
    )
    assert plan.origin.name.startswith("Chicago")
    assert 2 <= len(plan.routes) <= 3
    assert all(280 < r.route.distance_mi < 450 for r in plan.routes)
    assert plan.recommendation.reason

    heatmap = container.heatmap_service().build(HeatmapRequest(plan.corridor, departure, 45_000))
    assert len(heatmap.points) == 96
    assert len(heatmap.hours) == 49
