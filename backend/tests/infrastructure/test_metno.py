from datetime import UTC, datetime

import pytest
import requests
import responses

from planner.domain.models import LatLon
from planner.exceptions import UpstreamBadResponseError
from planner.infrastructure.http import JsonHttpClient
from planner.infrastructure.metno import MetNoWeather, parse_compact

URL = "https://wx.test/compact"
START = datetime(2026, 12, 26, 16, tzinfo=UTC)
END = datetime(2026, 12, 26, 18, tzinfo=UTC)


def payload():
    return {
        "properties": {
            "timeseries": [
                {
                    "time": "2026-12-26T16:00:00Z",
                    "data": {
                        "instant": {"details": {"wind_speed": 10.0, "air_temperature": 4.0}},
                        "next_1_hours": {
                            "summary": {"symbol_code": "rain"},
                            "details": {"precipitation_amount": 2.54},
                        },
                    },
                },
                {
                    "time": "2026-12-26T17:00:00Z",
                    "data": {
                        "instant": {"details": {"wind_speed": 5.0, "air_temperature": -2.0}},
                        "next_1_hours": {
                            "summary": {"symbol_code": "snow"},
                            "details": {"precipitation_amount": 1.27},
                        },
                    },
                },
                {
                    "time": "2026-12-26T18:00:00Z",
                    "data": {
                        "instant": {"details": {"wind_speed": 0.0, "air_temperature": 1.0}},
                        "next_1_hours": {
                            "summary": {"symbol_code": "cloudy"},
                            "details": {"precipitation_amount": 0.0},
                        },
                    },
                },
            ]
        }
    }


def test_parse_compact_converts_units_and_splits_rain_snow():
    series = parse_compact(payload(), START, END)
    assert series.times == (START, datetime(2026, 12, 26, 17, tzinfo=UTC), END)
    assert series.wind_mph[0] == pytest.approx(22.3693629205)
    assert series.rain_in_hr[0] == pytest.approx(0.1)
    assert series.snow_in_hr[0] == 0.0
    assert series.rain_in_hr[1] == 0.0
    assert series.snow_in_hr[1] == pytest.approx(0.05)


def test_parse_compact_rejects_missing_timeseries():
    with pytest.raises(UpstreamBadResponseError):
        parse_compact({}, START, END)


@responses.activate
def test_hourly_requests_each_point():
    responses.get(URL, json=payload())
    weather = MetNoWeather(JsonHttpClient("weather", session=requests.Session()), URL)
    result = weather.hourly([LatLon(41.85, -87.65), LatLon(38.62, -90.19)], START, END)
    assert len(result) == 2
    assert len(responses.calls) == 2
    assert "lat=41.8500" in responses.calls[0].request.url
    assert "lon=-87.6500" in responses.calls[0].request.url
