"""Risk engine tests: every threshold boundary and every load rule."""

import pytest

from planner.domain.models import RiskLevel, WeatherSample
from planner.domain.risk import (
    assess,
    classify_rain,
    classify_snow,
    classify_wind,
    format_number,
    load_rule_level,
)

L, M, H, S, NT = (
    RiskLevel.LOW,
    RiskLevel.MODERATE,
    RiskLevel.HIGH,
    RiskLevel.SEVERE,
    RiskLevel.NO_TRAVEL,
)


def calm(**overrides: float) -> WeatherSample:
    values = {"wind_mph": 0.0, "rain_in_hr": 0.0, "snow_in_hr": 0.0, **overrides}
    return WeatherSample(**values)


class TestScores:
    def test_scores_match_spec(self):
        assert [int(level) for level in (L, M, H, S, NT)] == [1, 2, 3, 4, 5]

    def test_labels(self):
        assert [lvl.label for lvl in RiskLevel] == [
            "Low",
            "Moderate",
            "High",
            "Severe",
            "No Travel",
        ]


class TestWind:
    @pytest.mark.parametrize(
        ("mph", "expected"),
        [
            (0, L),
            (24.9, L),
            (25, M),  # lower edge of 25-34
            (34, M),
            (34.9, M),
            (35, H),  # lower edge of 35-44
            (44.9, H),
            (45, S),  # lower edge of 45-54
            (54.9, S),
            (55, NT),  # >= 55
            (80, NT),
        ],
    )
    def test_bands(self, mph, expected):
        assert classify_wind(mph) is expected


class TestRain:
    @pytest.mark.parametrize(
        ("in_hr", "expected"),
        [
            (0, L),
            (0.099, L),
            (0.10, M),  # spec: exactly 0.10 = Moderate
            (0.249, M),
            (0.25, H),
            (0.499, H),
            (0.50, S),
            (1.00, S),  # No Travel is strictly > 1.00
            (1.001, NT),
            (2.5, NT),
        ],
    )
    def test_bands(self, in_hr, expected):
        assert classify_rain(in_hr) is expected


class TestSnow:
    @pytest.mark.parametrize(
        ("in_hr", "expected"),
        [
            (0, L),
            (0.49, L),
            (0.5, M),
            (0.99, M),
            (1.0, H),
            (1.99, H),
            (2.0, S),
            (3.0, S),  # No Travel is strictly > 3.0
            (3.01, NT),
        ],
    )
    def test_bands(self, in_hr, expected):
        assert classify_snow(in_hr) is expected


class TestLoadRules:
    @pytest.mark.parametrize(
        ("wind", "load", "expected"),
        [
            # Wind 45-54 AND load > 30,000 -> No Travel
            (45, 30_001, NT),
            (54.9, 45_000, NT),
            (45, 30_000, L),  # spec: exactly 30,000 is NOT > 30,000
            (50, 20_000, L),
            # Wind 35-44 AND load > 40,000 -> Severe
            (35, 40_001, S),
            (44.9, 80_000, S),
            (35, 40_000, L),  # exactly 40,000 is not > 40,000
            (40, 35_000, L),
            # Below the High band no load rule applies
            (34.9, 80_000, L),
            # Wind >= 55 is handled by the wind table, not the load rule
            (55, 80_000, L),
        ],
    )
    def test_load_rule_level(self, wind, load, expected):
        assert load_rule_level(wind, load) is expected

    @pytest.mark.parametrize("load", [0, 10_000, 30_000, 80_000])
    def test_wind_55_is_no_travel_for_any_load(self, load):
        assert assess(calm(wind_mph=55), load).level is NT

    def test_wind_45_light_load_is_severe(self):
        assert assess(calm(wind_mph=45), 30_000).level is S

    def test_wind_45_heavy_load_is_no_travel(self):
        result = assess(calm(wind_mph=45), 30_001)
        assert result.level is NT
        assert result.reason == "Wind 45 mph with 30,001 lb load (No Travel)"

    def test_wind_35_light_load_is_high(self):
        assert assess(calm(wind_mph=35), 40_000).level is H

    def test_wind_35_heavy_load_is_severe(self):
        result = assess(calm(wind_mph=35), 40_001)
        assert result.level is S
        assert result.reason == "Wind 35 mph with 40,001 lb load (Severe)"

    def test_load_rule_never_lowers_a_worse_condition(self):
        result = assess(calm(wind_mph=40, rain_in_hr=1.5), 45_000)
        assert result.level is NT
        assert result.reason == "Rain 1.5 in/hr (No Travel)"


class TestAssess:
    def test_takes_worst_condition(self):
        result = assess(calm(wind_mph=26, rain_in_hr=0.3, snow_in_hr=0.6), 10_000)
        assert result.level is H
        assert result.reason == "Rain 0.3 in/hr (High)"

    def test_reason_matches_spec_example(self):
        assert assess(calm(wind_mph=31), 10_000).reason == "Wind 31 mph (Moderate)"

    def test_reason_lists_every_condition_at_the_worst_level(self):
        result = assess(calm(wind_mph=30, snow_in_hr=0.7), 10_000)
        assert result.reason == "Wind 30 mph + Snow 0.7 in/hr (Moderate)"

    def test_low_reason(self):
        result = assess(calm(wind_mph=12.4), 45_000)
        assert result.level is L
        assert result.reason == "Wind 12.4 mph, no significant precipitation (Low)"

    def test_near_boundary_value_is_shown_unrounded(self):
        # 34.96 mph is Moderate; showing it as "35 mph" would contradict the label.
        assert assess(calm(wind_mph=34.96), 0).reason == "Wind 34.96 mph (Moderate)"
        assert assess(calm(snow_in_hr=0.999), 0).reason == "Snow 0.999 in/hr (Moderate)"
        assert assess(calm(rain_in_hr=0.249), 0).reason == "Rain 0.249 in/hr (Moderate)"


class TestFormatNumber:
    @pytest.mark.parametrize(
        ("value", "decimals", "expected"),
        [(31.0, 1, "31"), (34.56, 1, "34.6"), (0.1, 3, "0.1"), (0.0, 3, "0"), (100, 0, "100")],
    )
    def test_trims_trailing_zeros(self, value, decimals, expected):
        assert format_number(value, decimals) == expected
