import pytest
import requests
import responses

from planner.exceptions import UpstreamBadResponseError, UpstreamError, UpstreamRateLimitedError
from planner.infrastructure.http import JsonHttpClient

URL = "https://api.example.test/x"


@pytest.fixture
def client():
    # Plain session: no urllib3 retries, so each mocked response is seen once.
    return JsonHttpClient("weather", timeout_s=1, session=requests.Session())


@responses.activate
def test_returns_status_and_json(client):
    responses.get(URL, json={"ok": True}, status=200)
    result = client.get(URL, params={"a": 1})
    assert (result.status, result.payload) == (200, {"ok": True})
    assert responses.calls[0].request.url == f"{URL}?a=1"


@responses.activate
def test_4xx_json_is_returned_for_the_adapter_to_interpret(client):
    responses.get(URL, json={"code": "NoRoute"}, status=400)
    assert client.get(URL).status == 400


@responses.activate
def test_post_form_sends_body(client):
    responses.post(URL, json=[], status=200)
    client.post_form(URL, data={"latitude": "1,2"})
    assert responses.calls[0].request.body == "latitude=1%2C2"


@responses.activate
def test_429_maps_to_rate_limited_with_retry_after(client):
    responses.get(URL, status=429, headers={"Retry-After": "30"})
    with pytest.raises(UpstreamRateLimitedError) as info:
        client.get(URL)
    assert info.value.retry_after_s == 30
    assert "retry in about 30 s" in info.value.message


@responses.activate
def test_429_without_header(client):
    responses.get(URL, status=429)
    with pytest.raises(UpstreamRateLimitedError) as info:
        client.get(URL)
    assert info.value.retry_after_s is None


@responses.activate
def test_5xx_maps_to_upstream_error(client):
    responses.get(URL, status=503)
    with pytest.raises(UpstreamError) as info:
        client.get(URL)
    assert info.value.service == "weather"
    assert not isinstance(info.value, UpstreamRateLimitedError)


@responses.activate
def test_non_json_body(client):
    responses.get(URL, body="<html>", status=200)
    with pytest.raises(UpstreamBadResponseError):
        client.get(URL)


@responses.activate
def test_timeout(client):
    responses.get(URL, body=requests.Timeout("slow"))
    with pytest.raises(UpstreamError, match="timed out"):
        client.get(URL)


@responses.activate
def test_connection_error(client):
    responses.get(URL, body=requests.ConnectionError("down"))
    with pytest.raises(UpstreamError, match="unavailable"):
        client.get(URL)


def test_default_session_identifies_the_app_without_personal_data():
    client = JsonHttpClient("weather")
    assert client._session.headers["User-Agent"] == "spotter-route-planner/1.0"
