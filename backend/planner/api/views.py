"""HTTP endpoints. Views only validate input, call a use case and present the
result; all logic lives in ``planner.application`` / ``planner.domain``."""

from __future__ import annotations

from collections.abc import Callable

from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from planner.api.presenters import present_heatmap, present_plan
from planner.api.serializers import HeatmapQuerySerializer, PlanRequestSerializer
from planner.application import container
from planner.application.heatmap_service import HeatmapRequest, HeatmapService
from planner.application.plan_trip import PlanRequest, PlanTripService
from planner.domain.models import BoundingBox


class PlanView(APIView):
    """POST /api/plan"""

    service_factory: Callable[[], PlanTripService] = staticmethod(container.plan_trip_service)

    def post(self, request: Request) -> Response:
        serializer = PlanRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        plan = self.service_factory().plan(
            PlanRequest(
                origin=data["origin"],
                destination=data["destination"],
                departure=data["departure"],
                load_lb=data["load_lb"],
                spacing_mi=float(data["spacing_mi"]),
            )
        )
        return Response(present_plan(plan))


class HeatmapView(APIView):
    """GET /api/heatmap?south=&west=&north=&east=&departure=&load_lb="""

    service_factory: Callable[[], HeatmapService] = staticmethod(container.heatmap_service)

    def get(self, request: Request) -> Response:
        serializer = HeatmapQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        heatmap = self.service_factory().build(
            HeatmapRequest(
                corridor=BoundingBox(
                    south=data["south"], west=data["west"], north=data["north"], east=data["east"]
                ),
                departure=data["departure"],
                load_lb=data["load_lb"],
            )
        )
        return Response(present_heatmap(heatmap))


class HealthView(APIView):
    """GET /api/health — liveness probe; also used to warm a sleeping free-tier dyno."""

    def get(self, request: Request) -> Response:
        return Response({"status": "ok"})
