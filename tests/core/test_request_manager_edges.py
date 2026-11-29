"""Unit tests of the edge cases of the RequestManager and the GitHubClient (layer 1, core).

The basic Singleton behaviour is covered in test_request_manager.py. These tests cover what
the request manager does with the arguments of each call: headers, timeout, HTTP verbs and
the helpers it uses to write the log. They never call GitHub.
"""
import time

import pytest
import requests

from config import settings
from core import request_manager as request_manager_module
from core.api_client import GitHubClient
from core.request_manager import (
    MAX_LOGGED_BODY_CHARACTERS,
    RequestManager,
    milliseconds_since,
    shorten_for_log,
)

pytestmark = pytest.mark.no_token


def build_fake_response(status_code=200):
    response = requests.Response()
    response.status_code = status_code
    response._content = b""  # pylint: disable=protected-access
    return response


@pytest.fixture
def sent(monkeypatch):
    """Captures the arguments of every request the RequestManager sends."""
    calls = []

    def fake_request(method, url, **kwargs):
        calls.append({"method": method, "url": url, **kwargs})
        return build_fake_response()

    monkeypatch.setattr(RequestManager.get_instance().session, "request", fake_request)
    return calls


# ----------------------------------------------------------------- headers and timeout
def test_without_token_no_authorization_header_is_sent(sent):
    RequestManager().send("GET", "/user", token=None)

    assert "Authorization" not in sent[0]["headers"]


def test_an_empty_token_is_treated_as_anonymous(sent):
    RequestManager().send("GET", "/user", token="")

    assert "Authorization" not in sent[0]["headers"]


def test_extra_headers_of_the_caller_are_sent_together_with_the_token(sent):
    RequestManager().send("GET", "/user", token="token-a", headers={"If-None-Match": "etag-1"})

    assert sent[0]["headers"] == {"If-None-Match": "etag-1", "Authorization": "Bearer token-a"}


def test_the_headers_dictionary_of_the_caller_is_not_modified(sent):
    caller_headers = {"If-None-Match": "etag-1"}

    RequestManager().send("GET", "/user", token="token-a", headers=caller_headers)

    assert caller_headers == {"If-None-Match": "etag-1"}
    assert len(sent) == 1


def test_a_timeout_given_by_the_caller_replaces_the_default_one(sent):
    RequestManager().send("GET", "/user", timeout=1.5)

    assert sent[0]["timeout"] == 1.5


def test_the_token_header_is_not_left_in_the_shared_session(sent):
    RequestManager().send("GET", "/user", token="token-a")

    assert "Authorization" not in RequestManager().session.headers
    assert len(sent) == 1


def test_a_timeout_is_logged_and_raised(monkeypatch):
    def time_out(*_args, **_kwargs):
        raise requests.Timeout("read timed out")

    monkeypatch.setattr(RequestManager.get_instance().session, "request", time_out)

    with pytest.raises(requests.Timeout):
        RequestManager().send("GET", "/user")


def test_an_error_status_is_returned_and_not_raised(monkeypatch):
    monkeypatch.setattr(
        RequestManager.get_instance().session, "request", lambda *_args, **_kwargs: build_fake_response(500)
    )

    response = RequestManager().send("GET", "/user")

    assert response.status_code == 500


def test_reset_without_an_instance_does_nothing():
    RequestManager.reset()

    RequestManager.reset()

    assert RequestManager() is RequestManager()


# ----------------------------------------------------------------- GitHubClient verbs
@pytest.mark.parametrize(
    "call, expected_method, expected_argument",
    [
        (lambda client: client.get("/user", params={"page": 2}), "GET", {"params": {"page": 2}}),
        (lambda client: client.post("/gists", json={"a": 1}), "POST", {"json": {"a": 1}}),
        (lambda client: client.patch("/gists/1", json={"b": 2}), "PATCH", {"json": {"b": 2}}),
        (lambda client: client.put("/issues/1/lock", json={"c": 3}), "PUT", {"json": {"c": 3}}),
        (lambda client: client.delete("/gists/1"), "DELETE", {}),
    ],
    ids=["get", "post", "patch", "put", "delete"],
)
def test_each_verb_of_the_client_sends_its_method_and_arguments(sent, call, expected_method, expected_argument):
    call(GitHubClient(token=None))

    assert sent[0]["method"] == expected_method
    for name, value in expected_argument.items():
        assert sent[0][name] == value


def test_the_client_uses_the_token_of_the_env_file_by_default(monkeypatch):
    monkeypatch.setattr(settings, "TOKEN", "token-from-env")

    assert GitHubClient().token == "token-from-env"


def test_a_client_created_with_none_stays_anonymous(monkeypatch):
    monkeypatch.setattr(settings, "TOKEN", "token-from-env")

    assert GitHubClient(token=None).token is None


def test_a_client_never_keeps_a_closed_session_after_a_reset():
    client = GitHubClient(token=None)
    manager_before_the_reset = client.manager

    RequestManager.reset()

    assert client.manager is not manager_before_the_reset
    assert client.manager is RequestManager.get_instance()


# ----------------------------------------------------------------- log helpers
def test_a_body_of_exactly_the_limit_is_not_shortened():
    body = "x" * MAX_LOGGED_BODY_CHARACTERS

    assert shorten_for_log(body) == body


def test_a_body_one_character_over_the_limit_is_shortened():
    body = "x" * (MAX_LOGGED_BODY_CHARACTERS + 1)

    shortened = shorten_for_log(body)

    assert shortened.startswith("x" * MAX_LOGGED_BODY_CHARACTERS + "...")
    assert shortened.endswith(f"({MAX_LOGGED_BODY_CHARACTERS + 1} characters)")


def test_none_is_logged_as_text():
    assert shorten_for_log(None) == "None"


def test_milliseconds_since_returns_whole_milliseconds(monkeypatch):
    monkeypatch.setattr(request_manager_module.time, "perf_counter", lambda: 10.2506)

    assert milliseconds_since(10.0) == 251


def test_milliseconds_since_a_reading_taken_now_is_close_to_zero():
    assert 0 <= milliseconds_since(time.perf_counter()) < 50
