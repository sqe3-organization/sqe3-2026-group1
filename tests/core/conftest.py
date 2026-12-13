"""Fixtures shared by the unit tests of the framework (tests/core)."""
import logging

import pytest
from pytest_check import check_log

from core.logger import (
    FRAMEWORK_LOGGER_NAME,
    RUN_ID_ENVIRONMENT_VARIABLE,
    get_framework_handlers,
    shutdown_logging,
)


@pytest.fixture(autouse=True)
def isolated_logging(monkeypatch):
    framework_logger = logging.getLogger(FRAMEWORK_LOGGER_NAME)
    handlers_of_the_run = get_framework_handlers()
    level_of_the_run = framework_logger.level
    for handler in handlers_of_the_run:
        framework_logger.removeHandler(handler)
    monkeypatch.setenv(RUN_ID_ENVIRONMENT_VARIABLE, "unit_test_run")
    yield
    shutdown_logging()
    for handler in handlers_of_the_run:
        framework_logger.addHandler(handler)
    framework_logger.setLevel(level_of_the_run)


@pytest.fixture
def take_soft_failures():
    """Returns a function that hands over the soft failures recorded so far and forgets them.
    A unit test uses it to check that a helper failed without failing itself."""

    def hand_over_recorded_failures():
        recorded_failures = list(check_log.get_failures())
        check_log.clear_failures()
        return recorded_failures

    return hand_over_recorded_failures


def build_response(status_code=200, body=None, headers=None, elapsed_ms=10):
    """A real requests.Response, so the assertions of core/ are tested with the type they receive."""
    import datetime
    import json

    import requests

    response = requests.Response()
    response.status_code = status_code
    response._content = b"" if body is None else json.dumps(body).encode()
    response.headers.update({"X-GitHub-Request-Id": "ABC123"})
    if body is not None:
        response.headers["Content-Type"] = "application/json; charset=utf-8"
    response.headers.update(headers or {})
    response.elapsed = datetime.timedelta(milliseconds=elapsed_ms)
    return response


class FakeClient:
    def __init__(self, *responses):
        self.queue = list(responses)
        self.calls = []

    def _next(self, method, path, **kwargs):
        self.calls.append((method, path, kwargs))
        return self.queue.pop(0) if self.queue else build_response(200, [])

    def get(self, path, params=None):
        return self._next("GET", path, params=params)

    def post(self, path, json=None):
        return self._next("POST", path, json=json)

    def patch(self, path, json=None):
        return self._next("PATCH", path, json=json)

    def put(self, path, json=None):
        return self._next("PUT", path, json=json)

    def delete(self, path):
        return self._next("DELETE", path)


@pytest.fixture
def make_response():
    return build_response


@pytest.fixture
def fake_client():
    return FakeClient
