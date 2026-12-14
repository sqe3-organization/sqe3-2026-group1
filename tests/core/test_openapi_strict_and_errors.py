"""Unit tests of the error-response checks, the known mismatches and the strict mode (VALIDATE_SCHEMAS=strict).

They use a small OpenAPI description written in this file, so they need neither the network nor the 14 MB
description of GitHub.
"""

import importlib
import json
import re

import pytest
import requests

from config import settings
from core import openapi_spec, schema_validator
from core.request_manager import RequestManager
from core.schema_validator import (
    SchemaMismatchError,
    assert_error_matches_openapi,
    body_mismatches,
    check_error_openapi,
    check_openapi,
    fail_on_mismatch,
)

pytestmark = pytest.mark.no_token

JSON = "application/json"
SPEC = {
    "openapi": "3.0.3",
    "info": {"title": "mini", "version": "0"},
    "paths": {
        "/gists": {
            "post": {
                "responses": {
                    "201": {"description": "ok", "content": {JSON: {"schema": {"$ref": "#/components/schemas/gist"}}}},
                    "422": {"$ref": "#/components/responses/validation_failed"},
                }
            }
        },
        "/gists/{gist_id}": {
            "get": {
                "responses": {
                    "200": {"description": "ok", "content": {JSON: {"schema": {"$ref": "#/components/schemas/gist"}}}},
                    "404": {"$ref": "#/components/responses/not_found"},
                }
            }
        },
    },
    "components": {
        "schemas": {
            "gist": {"type": "object", "properties": {"id": {"type": "string"}, "archived_by": {"type": "object"}}},
            "basic-error": {"type": "object", "properties": {"message": {"type": "string"}}},
            "validation-error": {
                "type": "object",
                "required": ["message", "documentation_url"],
                "properties": {"message": {"type": "string"}, "documentation_url": {"type": "string"}},
            },
        },
        "responses": {
            "not_found": {
                "description": "nf",
                "content": {JSON: {"schema": {"$ref": "#/components/schemas/basic-error"}}},
            },
            "validation_failed": {
                "description": "vf",
                "content": {JSON: {"schema": {"$ref": "#/components/schemas/validation-error"}}},
            },
        },
    },
}


def reply(method, url, status, body=None):
    response = requests.Response()
    response.status_code = status
    response._content = b"" if body is None else json.dumps(body).encode()
    response.request = requests.Request(method, url).prepare()
    return response


# ----------------------------------------------------------------- error responses
def test_a_documented_error_is_checked_against_the_schema_of_that_operation():
    good = reply("POST", "https://api.github.com/gists", 422, {"message": "Invalid", "documentation_url": "u"})
    bad = reply("POST", "https://api.github.com/gists", 422, {"message": "Invalid"})

    assert check_error_openapi(good, SPEC) == []
    assert any("documentation_url" in item for item in check_error_openapi(bad, SPEC))


def test_an_undocumented_error_status_is_checked_against_the_common_error_schema():
    good = reply("POST", "https://api.github.com/gists", 401, {"message": "Bad credentials"})
    bad = reply("POST", "https://api.github.com/gists", 401, {"message": 401})

    assert check_openapi(good, SPEC) == ["status 401 is not documented for POST /gists"]  # the plain check reports it
    assert check_error_openapi(good, SPEC) == []  # the error check does not
    assert any(item.startswith("message:") for item in check_error_openapi(bad, SPEC))


def test_assert_error_matches_openapi_lists_the_mismatches_and_refuses_a_success_response():
    bad = reply("GET", "https://api.github.com/gists/abc", 404, {"message": 404})

    with pytest.raises(AssertionError, match=r"(?s)GET /gists/abc -> 404.*message:"):
        assert_error_matches_openapi(bad, SPEC)
    with pytest.raises(AssertionError, match="is not a client error"):
        assert_error_matches_openapi(reply("GET", "https://api.github.com/gists/abc", 200, {"id": "a"}), SPEC)


# ----------------------------------------------------------------- known mismatches
def test_a_known_mismatch_is_ignored_by_body_mismatches_but_not_by_check_openapi(monkeypatch):
    monkeypatch.setattr(schema_validator, "KNOWN_MISMATCHES", [re.compile(r"(^|\.)archived_by: None")])
    response = reply("GET", "https://api.github.com/gists/abc", 200, {"id": "a", "archived_by": None})

    assert check_openapi(response, SPEC) != []
    assert body_mismatches(response, SPEC) == []
    assert body_mismatches(reply("GET", "https://x/gists/abc", 200, {"id": 5}), SPEC) != []  # others still count


# ----------------------------------------------------------------- strict mode
def test_fail_on_mismatch_raises_only_for_a_body_that_does_not_match():
    fail_on_mismatch(reply("GET", "https://x/gists/abc", 200, {"id": "a"}), SPEC)
    with pytest.raises(SchemaMismatchError, match=r"(?s)VALIDATE_SCHEMAS=strict.*id:"):
        fail_on_mismatch(reply("GET", "https://x/gists/abc", 200, {"id": 5}), SPEC)
    assert issubclass(SchemaMismatchError, AssertionError)  # the test fails like any other assertion


def test_fail_on_mismatch_does_not_raise_for_findings_or_when_the_description_is_missing(monkeypatch):
    fail_on_mismatch(reply("GET", "https://x/users/nobody", 200, {"id": 5}), SPEC)  # operation not in the description
    fail_on_mismatch(reply("GET", "https://x/gists/abc", 401, {"message": "x"}), SPEC)  # status not documented

    def missing():
        raise openapi_spec.SpecNotAvailable("no description")

    monkeypatch.setattr(schema_validator.openapi_spec, "load_spec", missing)
    fail_on_mismatch(reply("GET", "https://x/gists/abc", 200, {"id": 5}))


@pytest.mark.parametrize(
    "value, mode",
    [
        ("false", "off"),
        ("", "off"),
        ("true", "log"),
        ("TRUE", "log"),
        ("strict", "strict"),
        ("Strict", "strict"),
        ("yes", "off"),
    ],
)
def test_the_validation_mode_is_read_from_the_environment(monkeypatch, value, mode):
    monkeypatch.setenv("VALIDATE_SCHEMAS", value)
    try:
        importlib.reload(settings)
        assert mode == settings.SCHEMA_VALIDATION_MODE
        assert settings.VALIDATE_SCHEMAS is (mode != "off")
    finally:
        monkeypatch.undo()
        importlib.reload(settings)


@pytest.fixture
def stub_request(monkeypatch):
    """The RequestManager gets a canned response for GET /gists/abc, and the description is the small one."""

    def stub(body, status=200):
        response = reply("GET", f"{settings.BASE_URL}/gists/abc", status, body)
        monkeypatch.setattr(RequestManager.get_instance().session, "request", lambda *a, **k: response)
        monkeypatch.setattr(schema_validator.openapi_spec, "load_spec", lambda: SPEC)
        return response

    return stub


def test_in_strict_mode_a_request_whose_body_does_not_match_fails_the_test(monkeypatch, stub_request):
    monkeypatch.setattr(settings, "VALIDATE_SCHEMAS", True)
    monkeypatch.setattr(settings, "SCHEMA_VALIDATION_MODE", "strict")
    stub_request({"id": 5})

    with pytest.raises(SchemaMismatchError):
        RequestManager.get_instance().send("GET", "/gists/abc", token="t")


def test_in_log_mode_the_same_request_is_only_written_to_the_log(monkeypatch, stub_request):
    monkeypatch.setattr(settings, "VALIDATE_SCHEMAS", True)
    monkeypatch.setattr(settings, "SCHEMA_VALIDATION_MODE", "log")
    response = stub_request({"id": 5})
    logged = []
    monkeypatch.setattr(RequestManager, "_log_schema_check", staticmethod(logged.append))

    assert RequestManager.get_instance().send("GET", "/gists/abc", token="t") is response
    assert logged == [response]


def test_in_strict_mode_a_matching_request_returns_the_response(monkeypatch, stub_request):
    monkeypatch.setattr(settings, "VALIDATE_SCHEMAS", True)
    monkeypatch.setattr(settings, "SCHEMA_VALIDATION_MODE", "strict")
    response = stub_request({"id": "a"})

    assert RequestManager.get_instance().send("GET", "/gists/abc", token="t") is response


def test_without_validation_the_request_manager_does_not_load_the_description(monkeypatch, stub_request):
    monkeypatch.setattr(settings, "VALIDATE_SCHEMAS", False)
    monkeypatch.setattr(settings, "SCHEMA_VALIDATION_MODE", "off")
    response = stub_request({"id": 5})
    monkeypatch.setattr(
        schema_validator.openapi_spec, "load_spec", lambda: pytest.fail("the description must not be loaded")
    )

    assert RequestManager.get_instance().send("GET", "/gists/abc", token="t") is response
