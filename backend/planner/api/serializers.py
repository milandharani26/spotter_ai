"""Request validation. Output is shaped by ``presenters`` (plain dicts) —
read-only nested output doesn't benefit from DRF serializer machinery."""

from __future__ import annotations

from rest_framework import serializers

from planner.domain.sampling import ALLOWED_SPACINGS_MI

MAX_LOAD_LB = 100_000  # well above the 80,000 lb US federal gross limit


class PlanRequestSerializer(serializers.Serializer):
    origin = serializers.CharField(max_length=200, trim_whitespace=True)
    destination = serializers.CharField(max_length=200, trim_whitespace=True)
    departure = serializers.DateTimeField()
    load_lb = serializers.FloatField(min_value=0, max_value=MAX_LOAD_LB)
    spacing_mi = serializers.ChoiceField(choices=ALLOWED_SPACINGS_MI, default=25)

    def validate(self, attrs: dict) -> dict:
        if attrs["origin"].casefold() == attrs["destination"].casefold():
            raise serializers.ValidationError(
                {"destination": "Destination must be different from origin."}
            )
        return attrs


class HeatmapQuerySerializer(serializers.Serializer):
    south = serializers.FloatField(min_value=-90, max_value=90)
    west = serializers.FloatField(min_value=-180, max_value=180)
    north = serializers.FloatField(min_value=-90, max_value=90)
    east = serializers.FloatField(min_value=-180, max_value=180)
    departure = serializers.DateTimeField()
    load_lb = serializers.FloatField(min_value=0, max_value=MAX_LOAD_LB)
