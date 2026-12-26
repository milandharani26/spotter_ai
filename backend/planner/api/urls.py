from django.urls import path

from planner.api.views import HealthView, HeatmapView, PlanView

urlpatterns = [
    path("plan", PlanView.as_view(), name="plan"),
    path("heatmap", HeatmapView.as_view(), name="heatmap"),
    path("health", HealthView.as_view(), name="health"),
]
