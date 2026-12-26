from datetime import UTC, datetime
from urllib.parse import parse_qs

import pytest
import requests
import responses

from planner.domain.models import LatLon
from planner.exceptions import UpstreamBadResponseError, UpstreamRateLimitedError
from planner.infrastructure.http import JsonHttpClient
from planner.infrastructure.weather import OpenMeteoWeather, parse_series

URL = "https://wx.test/v1/forecast"
START = datetime(2026, 12, 23, 12, tzinfo=UTC)
END = datetime(2026, 12, 23, 13, tzinfo=UTC)


def location(wind=(9.9, 11.4), rain=(0.0, 0.016), snow=(0.0, 0.0)):
    return {
        "hourly": {
            "time": ["2026-12-23T12:00", "2026-12-23T13:00"],
            "wind_speed_10m": list(wind),
            "rain": list(rain),
            "snowfall": list(snow),
        }
    }


@pytest.fixture
def weather():
    return OpenMeteoWeather(JsonHttpClient("weather", session=requests.Session()), URL)


def test_parse_series():
    series = parse_series(location())
    assert series.times == (START, END)
    assert series.wind_mph == (9.9, 11.4)
    assert series.rain_in_hr == (0.0, 0.016)


def test_null_values_become_zero():
    series = parse_series(location(rain=(None, 0.2)))
    assert series.rain_in_hr == (0.0, 0.2)


@pytest.mark.parametrize(
    "bad",
    [{}, {"hourly": {"time": "x"}}, {"hourly": {"time": ["2026-12-23T12:00"], "rain": []}}],
)
def test_parse_series_rejects_malformed(bad):
    with pytest.raises(UpstreamBadResponseError):
        parse_series(bad)


@responses.activate
def test_one_batched_post_for_all_points(weather):
    responses.post(URL, json=[location(), location(wind=(30, 31))])
    result = weather.hourly([LatLon(41.85, -87.65), LatLon(38.62, -90.19)], START, END)

    assert len(responses.calls) == 1
    body = parse_qs(responses.calls[0].request.body)
    assert body["latitude"] == ["41.8500,38.6200"]
    assert body["longitude"] == ["-87.6500,-90.1900"]
    assert body["hourly"] == ["wind_speed_10m,rain,snowfall"]
    assert body["wind_speed_unit"] == ["mph"]
    assert body["precipitation_unit"] == ["inch"]
    assert body["start_hour"] == ["2026-12-23T12:00"]
    assert body["end_hour"] == ["2026-12-23T13:00"]
    assert result[1].wind_mph == (30, 31)


@responses.activate
def test_single_location_object_response(weather):
    responses.post(URL, json=location())
    assert len(weather.hourly([LatLon(41.85, -87.65)], START, END)) == 1


def test_no_points_no_request(weather):
    assert weather.hourly([], START, END) == []


@responses.activate
def test_count_mismatch(weather):
    responses.post(URL, json=[location()])
    with pytest.raises(UpstreamBadResponseError):
        weather.hourly([LatLon(1, 1), LatLon(2, 2)], START, END)


@responses.activate
def test_400_reason_is_kept_for_logs(weather):
    responses.post(URL, json={"error": True, "reason": "out of range"}, status=400)
    with pytest.raises(UpstreamBadResponseError) as info:
        weather.hourly([LatLon(1, 1)], START, END)
    assert "out of range" in info.value.detail


@responses.activate
def test_rate_limit_surfaces_clear_message(weather):
    responses.post(URL, status=429)
    with pytest.raises(UpstreamRateLimitedError, match="weather service is rate-limiting"):
        weather.hourly([LatLon(1, 1)], START, END)
