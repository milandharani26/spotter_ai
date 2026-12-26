"""Thin JSON-over-HTTP client with consistent error mapping.

Every adapter talks to the network through this class. Transport failures,
429s and 5xx responses therefore surface as the same typed errors no matter
which API produced them.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from planner.exceptions import UpstreamBadResponseError, UpstreamError, UpstreamRateLimitedError

logger = logging.getLogger(__name__)

USER_AGENT = "spotter-route-planner/1.0"


@dataclass(frozen=True, slots=True)
class HttpResult:
    status: int
    payload: Any


def _default_session() -> requests.Session:
    session = requests.Session()
    retry = Retry(
        total=2,
        backoff_factor=0.3,
        status_forcelist=(502, 503, 504),
        allowed_methods=frozenset({"GET", "POST"}),
        raise_on_status=False,
        respect_retry_after_header=False,
    )
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.headers["User-Agent"] = USER_AGENT
    return session


class JsonHttpClient:
    def __init__(
        self, service: str, timeout_s: float = 20.0, session: requests.Session | None = None
    ) -> None:
        self._service = service
        self._timeout = timeout_s
        self._session = session or _default_session()

    def get(self, url: str, params: dict[str, Any] | None = None) -> HttpResult:
        return self._send("GET", url, params=params)

    def post_form(self, url: str, data: dict[str, Any]) -> HttpResult:
        return self._send("POST", url, data=data)

    def _send(self, method: str, url: str, **kwargs: Any) -> HttpResult:
        try:
            response = self._session.request(method, url, timeout=self._timeout, **kwargs)
        except requests.Timeout as exc:
            logger.warning("%s timed out: %s", self._service, exc)
            raise UpstreamError(
                self._service, f"The {self._service} service timed out. Please retry."
            ) from exc
        except requests.RequestException as exc:
            logger.warning("%s request failed: %s", self._service, exc)
            raise UpstreamError(self._service) from exc

        if response.status_code == 429:
            raise UpstreamRateLimitedError(self._service, _retry_after(response))
        if response.status_code >= 500:
            logger.warning("%s returned HTTP %s", self._service, response.status_code)
            raise UpstreamError(self._service)

        try:
            payload = response.json()
        except ValueError as exc:
            raise UpstreamBadResponseError(self._service, "response was not JSON") from exc
        return HttpResult(status=response.status_code, payload=payload)


def _retry_after(response: requests.Response) -> int | None:
    value = response.headers.get("Retry-After", "")
    return int(value) if value.isdigit() else None
