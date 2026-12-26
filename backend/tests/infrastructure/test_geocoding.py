import pytest
import requests
import responses

from planner.domain.models import LatLon
from planner.exceptions import LocationNotFoundError, UpstreamBadResponseError
from planner.infrastructure.geocoding import (
    OpenMeteoGeocoder,
    parse_coordinates,
    pick_result,
    split_query,
)
from planner.infrastructure.http import JsonHttpClient

URL = "https://geo.test/v1/search"

SPRINGFIELDS = [
    {"name": "Springfield", "latitude": 39.8, "longitude": -89.64, "admin1": "Illinois",
     "country": "United States", "country_code": "US", "population": 116_250},
    {"name": "Springfield", "latitude": 37.21, "longitude": -93.29, "admin1": "Missouri",
     "country": "United States", "country_code": "US", "population": 169_176},
]  # fmt: skip


@pytest.fixture
def geocoder():
    return OpenMeteoGeocoder(JsonHttpClient("geocoding", session=requests.Session()), URL)


class TestParsing:
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("41.85, -87.65", LatLon(41.85, -87.65)),
            ("  -33.9,151.2 ", LatLon(-33.9, 151.2)),
            ("91, 0", None),
            ("0, 181", None),
            ("Chicago, IL", None),
            ("41.85", None),
        ],
    )
    def test_parse_coordinates(self, text, expected):
        assert parse_coordinates(text) == expected

    def test_split_query(self):
        assert split_query(" Chicago , IL ") == ("Chicago", "IL")
        assert split_query("Chicago") == ("Chicago", None)


class TestPickResult:
    def test_most_populous_without_qualifier(self):
        assert pick_result(SPRINGFIELDS, None)["admin1"] == "Missouri"

    @pytest.mark.parametrize("qualifier", ["IL", "il", "Illinois"])
    def test_state_abbreviation_or_name(self, qualifier):
        assert pick_result(SPRINGFIELDS, qualifier)["admin1"] == "Illinois"

    def test_country_code(self):
        assert pick_result(SPRINGFIELDS, "US")["admin1"] == "Missouri"

    def test_unmatched_qualifier(self):
        assert pick_result(SPRINGFIELDS, "TX") is None

    def test_no_results(self):
        assert pick_result([], None) is None


class TestGeocoder:
    @responses.activate
    def test_resolves_city_state(self, geocoder):
        responses.get(URL, json={"results": SPRINGFIELDS})
        place = geocoder.geocode("Springfield, IL")
        assert place.point == LatLon(39.8, -89.64)
        assert place.name == "Springfield, Illinois, US"
        assert "name=Springfield" in responses.calls[0].request.url

    def test_coordinates_skip_the_network(self, geocoder):
        place = geocoder.geocode("41.85, -87.65")
        assert place.point == LatLon(41.85, -87.65)
        assert place.name == "41.8500, -87.6500"

    @responses.activate
    def test_not_found(self, geocoder):
        responses.get(URL, json={"generationtime_ms": 0.1})  # no "results" key
        with pytest.raises(LocationNotFoundError, match="Atlantis"):
            geocoder.geocode("Atlantis")

    def test_too_short(self, geocoder):
        with pytest.raises(LocationNotFoundError):
            geocoder.geocode("X")

    @responses.activate
    def test_bad_status(self, geocoder):
        responses.get(URL, json={"error": True}, status=400)
        with pytest.raises(UpstreamBadResponseError):
            geocoder.geocode("Chicago")
