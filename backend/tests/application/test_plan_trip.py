from datetime import timedelta

import pytest

from planner.application.plan_trip import PlanRequest, PlanTripService
from planner.application.route_finder import RouteFinder
from planner.domain.models import LatLon, Place, RiskLevel, WeatherSample
from planner.domain.recommendation import ALL_UNSAFE_NOTICE
from planner.exceptions import InvalidTripError, LocationNotFoundError
from tests.fakes import (
    NOW,
    FakeGeocoder,
    FakeRouter,
    FakeWeather,
    FixedClock,
    line_route,
)

ORIGIN = Place("Origin", LatLon(40.0, -90.0))
DEST = Place("Destination", LatLon(40.0, -88.0))
PLACES = {"origin": ORIGIN, "destination": DEST}

# Fastest route runs straight east; the alternative bows north.
DIRECT = line_route([ORIGIN.point, DEST.point])
NORTHERN = line_route([ORIGIN.point, LatLon(40.6, -89.0), DEST.point])


def build(router=None, weather=None, clock=None, places=None) -> PlanTripService:
    router = router or FakeRouter(direct=[DIRECT, NORTHERN])
    return PlanTripService(
        geocoder=FakeGeocoder(places or PLACES),
        route_finder=RouteFinder(router, target=2),
        weather=weather or FakeWeather(),
        clock=clock or FixedClock(),
    )


def request(**overrides) -> PlanRequest:
    values = {
        "origin": "Origin",
        "destination": "Destination",
        "departure": NOW + timedelta(hours=1),
        "load_lb": 20_000,
        "spacing_mi": 25,
        **overrides,
    }
    return PlanRequest(**values)


class TestHappyPath:
    def test_plan_shape(self):
        plan = build().plan(request())
        assert plan.origin == ORIGIN
        assert len(plan.routes) == 2
        assert plan.spacing_mi == 25
        assert plan.notices == ()
        first = plan.routes[0]
        assert first.checkpoints[0].checkpoint.mile == 0
        assert first.checkpoints[-1].checkpoint.mile == pytest.approx(
            first.route.distance_mi, abs=0.1
        )
        assert first.summary.worst is RiskLevel.LOW
        assert plan.corridor.south == pytest.approx(39.5)
        assert plan.corridor.north == pytest.approx(41.1)

    def test_one_weather_call_for_every_checkpoint_of_every_route(self):
        weather = FakeWeather()
        plan = build(weather=weather).plan(request())
        total = sum(len(r.checkpoints) for r in plan.routes)
        assert len(weather.calls) == 1
        assert weather.calls[0][0] == total

    def test_weather_is_taken_at_each_checkpoints_eta_not_now(self):
        departure = NOW + timedelta(hours=1)

        def storm_arrives_later(point, moment):
            # Calm for the first hour after departure, then a gale.
            wind = 50 if moment >= departure + timedelta(hours=1) else 5
            return WeatherSample(wind, 0, 0)

        plan = build(weather=FakeWeather(storm_arrives_later)).plan(request(departure=departure))
        route = plan.routes[0]  # ~106 mi at 60 mph
        levels = [(cp.checkpoint.mile, cp.risk.level) for cp in route.checkpoints]
        assert levels[0] == (0, RiskLevel.LOW)
        assert levels[1] == (25, RiskLevel.LOW)  # ETA +25 min -> calm hour
        assert levels[-1][1] is RiskLevel.SEVERE  # ETA ~+1h46 -> gale hour

    def test_checkpoint_reason_is_attached(self):
        plan = build(weather=FakeWeather(lambda p, t: WeatherSample(31, 0, 0))).plan(request())
        assert plan.routes[0].checkpoints[1].risk.reason == "Wind 31 mph (Moderate)"


class TestAcceptanceLoadChangesRecommendation:
    """Spec acceptance check: the same trip at 20,000 lb vs 45,000 lb can
    change the recommendation via the load rules."""

    @staticmethod
    def weather(point: LatLon, moment) -> WeatherSample:
        if abs(point.lat - 40.0) < 0.01 and -89.6 < point.lon < -88.5:
            return WeatherSample(wind_mph=40, rain_in_hr=0, snow_in_hr=0)  # High wind band
        if point.lat > 40.1:
            return WeatherSample(wind_mph=10, rain_in_hr=0.3, snow_in_hr=0)  # High rain band
        return WeatherSample(wind_mph=5, rain_in_hr=0, snow_in_hr=0)

    def plan_for(self, load_lb: float):
        return build(weather=FakeWeather(self.weather)).plan(request(load_lb=load_lb))

    def test_light_load_prefers_the_windy_but_shorter_high_exposure_route(self):
        plan = self.plan_for(20_000)
        direct, northern = plan.routes
        assert direct.summary.severe_mi == northern.summary.severe_mi == 0
        assert direct.summary.high_mi < northern.summary.high_mi
        assert plan.recommendation.route_id == direct.id
        assert plan.recommendation.reason.startswith("Fewest severe miles (0), then fewest high")

    def test_heavy_load_turns_high_wind_severe_and_flips_the_choice(self):
        plan = self.plan_for(45_000)
        direct, northern = plan.routes
        assert direct.summary.severe_mi > 0
        assert northern.summary.severe_mi == 0
        assert plan.recommendation.route_id == northern.id
        assert "with 45,000 lb load (Severe)" in direct.checkpoints[1].risk.reason


class TestNotices:
    def test_all_routes_unsafe(self):
        plan = build(weather=FakeWeather(lambda p, t: WeatherSample(60, 0, 0))).plan(request())
        assert plan.recommendation.all_routes_unsafe
        assert plan.notices[0] == ALL_UNSAFE_NOTICE

    def test_fewer_routes_than_target(self):
        plan = build(router=FakeRouter(direct=[DIRECT])).plan(request())
        assert "Only 1 distinct route found for this trip." in plan.notices

    def test_spacing_raised_for_long_trips(self):
        far = Place("Far", LatLon(40.0, -60.0))  # ~1,590 mi from origin
        long_route = line_route([ORIGIN.point, far.point], densify=200)
        service = build(
            router=FakeRouter(direct=[long_route, long_route]),
            places={"origin": ORIGIN, "far": far},
        )
        plan = service.plan(request(destination="Far", spacing_mi=10))
        assert plan.spacing_mi == 25
        assert len(plan.routes[0].checkpoints) <= 120
        assert any("spacing raised to 25 mi" in n for n in plan.notices)

    def test_eta_fallback_is_reported(self):
        from dataclasses import replace

        no_annotations = replace(DIRECT, segment_durations_s=())
        plan = build(router=FakeRouter(direct=[no_annotations])).plan(request())
        assert any("constant average speed" in n for n in plan.notices)


class TestValidation:
    def test_departure_in_the_past(self):
        with pytest.raises(InvalidTripError, match="in the past") as info:
            build().plan(request(departure=NOW - timedelta(minutes=16)))
        assert info.value.field == "departure"

    def test_small_grace_for_form_fill_time(self):
        build().plan(request(departure=NOW - timedelta(minutes=10)))

    def test_departure_beyond_horizon(self):
        with pytest.raises(InvalidTripError, match="within the next 13 days"):
            build().plan(request(departure=NOW + timedelta(days=13, minutes=1)))

    def test_arrival_beyond_forecast(self):
        slow = line_route([ORIGIN.point, DEST.point], mph=1)  # ~106 h drive
        with pytest.raises(InvalidTripError, match="beyond the 16-day forecast"):
            build(router=FakeRouter(direct=[slow])).plan(
                request(departure=NOW + timedelta(days=12))
            )

    def test_same_place(self):
        places = {"origin": ORIGIN, "destination": Place("Same", ORIGIN.point)}
        with pytest.raises(InvalidTripError, match="same place"):
            build(places=places).plan(request())

    @pytest.mark.parametrize("field", ["origin", "destination"])
    def test_unknown_location_names_the_field(self, field):
        with pytest.raises(LocationNotFoundError) as info:
            build().plan(request(**{field: "Atlantis"}))
        assert info.value.field == field
        assert "Atlantis" in info.value.message
