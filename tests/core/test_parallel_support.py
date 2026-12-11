"""Unit tests for write latency thresholds and RequestManager rate-limit retries."""
from datetime import timedelta
from unittest.mock import Mock

import pytest
import requests

from config import settings
from core import request_manager as request_manager_module
from core.assertions import assert_common, max_response_time_ms
from core.request_manager import RequestManager

pytestmark = pytest.mark.no_token


def build_response(status_code=200, text="", headers=None, method=None, elapsed_ms=100):
    response = requests.Response()
    response.status_code = status_code
    response._content = text.encode()  # pylint: disable=protected-access
    response.headers.update(
        headers or {"Content-Type": "application/json", "X-GitHub-Request-Id": "AB12:CD34"}
    )
    response.elapsed = timedelta(milliseconds=elapsed_ms)
    if method:
        response.request = requests.Request(method, "https://api.github.com/test").prepare()
    return response


# ----------------------------------------------------------------- latency threshold
def test_reads_use_the_read_threshold():
    assert max_response_time_ms(build_response(method="GET")) == settings.MAX_RESPONSE_TIME_MS


def test_response_without_request_falls_back_to_read_threshold():
    assert max_response_time_ms(build_response(method=None)) == settings.MAX_RESPONSE_TIME_MS


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
def test_writes_use_the_write_threshold(method):
    assert max_response_time_ms(build_response(method=method)) == settings.MAX_WRITE_RESPONSE_TIME_MS


def test_a_slow_write_under_write_threshold_passes_while_a_slow_read_fails(take_soft_failures):
    slow_ms = settings.MAX_RESPONSE_TIME_MS + 500

    assert_common(build_response(method="POST", elapsed_ms=slow_ms))
    assert take_soft_failures() == []

    assert_common(build_response(method="GET", elapsed_ms=slow_ms))
    failures = take_soft_failures()
    assert len(failures) == 1
    assert "response took" in failures[0]


def test_a_write_exceeding_the_write_threshold_fails(take_soft_failures):
    too_slow_ms = settings.MAX_WRITE_RESPONSE_TIME_MS + 1

    assert_common(build_response(method="POST", elapsed_ms=too_slow_ms))

    failures = take_soft_failures()
    assert len(failures) == 1
    assert "response took" in failures[0]


# ----------------------------------------------------------------- rate limit retries
@pytest.fixture
def manager(monkeypatch):
    monkeypatch.setattr(request_manager_module.time, "sleep", Mock())
    monkeypatch.setattr(settings, "RATE_LIMIT_MAX_RETRIES", 2)
    RequestManager.reset()
    instance = RequestManager.get_instance()
    yield instance
    RequestManager.reset()


def test_secondary_rate_limit_and_429_are_detected():
    limited_body = build_response(403, "You have exceeded a secondary rate limit")
    limited_header = build_response(403, '{"message": "Forbidden"}', headers={"Retry-After": "10"})

    assert RequestManager.is_rate_limited(limited_body) is True
    assert RequestManager.is_rate_limited(limited_header) is True
    assert RequestManager.is_rate_limited(build_response(429)) is True


def test_normal_permission_and_not_found_errors_are_not_rate_limits():
    assert RequestManager.is_rate_limited(build_response(403, '{"message": "Forbidden"}')) is False
    assert RequestManager.is_rate_limited(build_response(404)) is False


def test_wait_uses_retry_after_capped_by_maximum(monkeypatch):
    monkeypatch.setattr(settings, "RATE_LIMIT_DEFAULT_WAIT_SECONDS", 20)
    monkeypatch.setattr(settings, "RATE_LIMIT_MAX_WAIT_SECONDS", 60)

    assert RequestManager.seconds_to_wait(build_response(403, headers={"Retry-After": "7"})) == 7
    assert RequestManager.seconds_to_wait(build_response(403, headers={"Retry-After": "999"})) == 60
    assert RequestManager.seconds_to_wait(build_response(403, headers={"Retry-After": "invalid"})) == 20


def test_rate_limited_request_is_retried_until_it_succeeds(manager):
    limited = build_response(403, "secondary rate limit")
    ok = build_response(201)
    manager.session.request = Mock(side_effect=[limited, ok])

    response = manager.send("POST", "/user/repos", token="t")

    assert response.status_code == 201
    assert manager.session.request.call_count == 2


def test_retries_stop_after_maximum(manager):
    manager.session.request = Mock(return_value=build_response(403, "secondary rate limit"))

    response = manager.send("POST", "/user/repos", token="t")

    assert response.status_code == 403
    assert manager.session.request.call_count == 3  # initial call + 2 retries


def test_normal_error_is_not_retried(manager):
    manager.session.request = Mock(return_value=build_response(404))

    manager.send("GET", "/x", token="t")

    assert manager.session.request.call_count == 1
