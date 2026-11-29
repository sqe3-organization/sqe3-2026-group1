"""Fixtures shared by the unit tests of the framework (tests/core)."""

import logging

import pytest

from core.logger import (
    FRAMEWORK_LOGGER_NAME,
    RUN_ID_ENVIRONMENT_VARIABLE,
    get_framework_handlers,
    shutdown_logging,
)


@pytest.fixture
def isolated_logging(monkeypatch):
    """Provides isolated logging handlers for unit tests."""
    logger = logging.getLogger(FRAMEWORK_LOGGER_NAME)
    previous_handlers = get_framework_handlers()

    for handler in previous_handlers:
        logger.removeHandler(handler)

    monkeypatch.delenv(RUN_ID_ENVIRONMENT_VARIABLE, raising=False)

    yield logger

    shutdown_logging()


class FakeResponse:
    """Simulates an HTTP response without making a network request."""

    def __init__(self, status_code, json_data=None):
        self.status_code = status_code
        self._json_data = json_data

    def json(self):
        return self._json_data


class FakeClient:
    """Simulates the HTTP methods used by the framework helpers."""

    def __init__(self, *responses):
        self.calls = []
        self.responses = list(responses)

    def _request(self, method, path, **kwargs):
        self.calls.append((method, path, kwargs))

        if self.responses:
            return self.responses.pop(0)

        return FakeResponse(200, {})

    def get(self, path, **kwargs):
        return self._request("GET", path, **kwargs)

    def post(self, path, **kwargs):
        return self._request("POST", path, **kwargs)

    def patch(self, path, **kwargs):
        return self._request("PATCH", path, **kwargs)

    def put(self, path, **kwargs):
        return self._request("PUT", path, **kwargs)

    def delete(self, path, **kwargs):
        return self._request("DELETE", path, **kwargs)


@pytest.fixture
def fake_client():
    """Provides a factory for creating fake HTTP clients."""
    return FakeClient


@pytest.fixture
def make_response():
    """Provides a factory for creating fake HTTP responses."""
    return FakeResponse
