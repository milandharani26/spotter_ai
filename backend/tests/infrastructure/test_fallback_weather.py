from datetime import UTC, datetime

from planner.domain.models import HourlySeries, LatLon
from planner.exceptions import UpstreamRateLimitedError
from planner.infrastructure.fallback_weather import FallbackWeatherProvider

START = datetime(2026, 12, 26, 16, tzinfo=UTC)
END = datetime(2026, 12, 26, 17, tzinfo=UTC)
SERIES = HourlySeries(
    times=(START, END),
    wind_mph=(10.0, 11.0),
    rain_in_hr=(0.0, 0.0),
    snow_in_hr=(0.0, 0.0),
)


class StubWeather:
    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error
        self.calls = 0

    def hourly(self, points, start, end):
        self.calls += 1
        if self.error:
            raise self.error
        return self.result


def test_uses_primary_when_it_succeeds():
    primary = StubWeather(result=[SERIES])
    fallback = StubWeather(result=[SERIES])
    provider = FallbackWeatherProvider(primary, fallback)
    assert provider.hourly([LatLon(1, 1)], START, END) == [SERIES]
    assert primary.calls == 1
    assert fallback.calls == 0


def test_uses_fallback_when_primary_is_rate_limited():
    primary = StubWeather(error=UpstreamRateLimitedError("weather", 27000))
    fallback = StubWeather(result=[SERIES])
    provider = FallbackWeatherProvider(primary, fallback)
    assert provider.hourly([LatLon(1, 1)], START, END) == [SERIES]
    assert primary.calls == 1
    assert fallback.calls == 1
