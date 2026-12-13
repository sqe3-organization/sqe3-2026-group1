"""Unit tests of the reusable checks (core/assertions.py and core/label_assertions.py).

Every API test depends on these helpers, so a helper that never fails would hide real defects.
Each check is tested with a response that must pass and with one that must fail.
The responses are built in memory: no request reaches GitHub.
"""
import json
from datetime import timedelta
from types import SimpleNamespace

import pytest
import requests
from jsonschema import ValidationError

from config import settings
from core.assertions import (
    assert_common,
    assert_error,
    assert_error_contains,
    assert_has_more_pages,
    assert_is_single_page,
    assert_no_content,
    assert_schema,
)
from core.label_assertions import (
    assert_label_can_be_retrieved,
    assert_label_does_not_exist,
    assert_label_matches,
    assert_same_color_ignoring_case,
    label_path,
)
from core.schemas import ISSUE_SCHEMA

pytestmark = pytest.mark.no_token

ERROR_BODY = {"message": "Validation Failed", "documentation_url": "https://docs.github.com/rest"}
NEXT_AND_LAST_LINKS = (
    '<https://api.github.com/x?page=2>; rel="next", <https://api.github.com/x?page=5>; rel="last"'
)


def build_response(status_code=200, body=None, elapsed_ms=100, headers=None):
    """A requests.Response that was never sent over the network."""
    response = requests.Response()
    response.status_code = status_code
    response._content = b"" if body is None else json.dumps(body).encode()  # pylint: disable=protected-access
    response.elapsed = timedelta(milliseconds=elapsed_ms)
    default_headers = {"Content-Type": "application/json; charset=utf-8", "X-GitHub-Request-Id": "AB12:CD34"}
    response.headers.update(default_headers if headers is None else headers)
    return response


# ----------------------------------------------------------------- assert_common
def test_common_checks_pass_for_a_fast_json_response():
    assert_common(build_response())


def test_common_checks_fail_when_the_response_is_too_slow(take_soft_failures):
    slow = build_response(elapsed_ms=settings.MAX_RESPONSE_TIME_MS + 1)

    assert_common(slow)

    failures = take_soft_failures()
    assert len(failures) == 1
    assert "response took" in failures[0]


def test_common_checks_fail_when_the_content_type_is_not_json(take_soft_failures):
    html = build_response(headers={"Content-Type": "text/html", "X-GitHub-Request-Id": "AB12"})

    assert_common(html)

    failures = take_soft_failures()
    assert len(failures) == 1
    assert "not JSON" in failures[0]


def test_common_checks_fail_without_the_request_id_header(take_soft_failures):
    without_request_id = build_response(headers={"Content-Type": "application/json"})

    assert_common(without_request_id)

    failures = take_soft_failures()
    assert len(failures) == 1
    assert "X-GitHub-Request-Id header is missing" in failures[0]


def test_common_checks_report_every_failed_check_together(take_soft_failures):
    slow_html_without_request_id = build_response(
        elapsed_ms=settings.MAX_RESPONSE_TIME_MS + 1, headers={"Content-Type": "text/html"}
    )

    assert_common(slow_html_without_request_id)

    failures = take_soft_failures()
    assert len(failures) == 3
    assert "response took" in failures[0]
    assert "not JSON" in failures[1]
    assert "X-GitHub-Request-Id header is missing" in failures[2]


def test_common_checks_do_not_fail_when_the_content_type_header_is_missing_on_a_204(take_soft_failures):
    no_content = build_response(status_code=204, headers={"X-GitHub-Request-Id": "AB12"})

    assert_common(no_content)

    assert not take_soft_failures()


def test_common_checks_do_not_ask_for_json_on_a_204():
    no_content = build_response(status_code=204, headers={"X-GitHub-Request-Id": "AB12"})

    assert_common(no_content)


# ----------------------------------------------------------------- assert_schema
def test_schema_check_passes_for_a_valid_body():
    assert_schema({"message": "Not Found", "documentation_url": "https://docs.github.com"}, {
        "type": "object", "required": ["message"],
    })


def test_schema_check_names_the_wrong_field():
    issue_with_text_number = {
        "id": 1, "number": "7", "title": "t", "state": "open", "user": {"login": "x"}, "labels": [],
        "assignees": [], "locked": False, "created_at": "2026-11-29T12:00:00Z", "html_url": "https://github.com",
    }

    with pytest.raises(ValidationError) as error:
        assert_schema(issue_with_text_number, ISSUE_SCHEMA)

    assert list(error.value.path) == ["number"]


# ----------------------------------------------------------------- assert_error
def test_error_check_passes_for_the_expected_status_and_message():
    assert_error(build_response(422, ERROR_BODY), 422, "Validation Failed")


def test_error_check_fails_for_another_status():
    with pytest.raises(AssertionError):
        assert_error(build_response(404, ERROR_BODY), 422, "Validation Failed")


def test_error_check_fails_for_another_message():
    with pytest.raises(AssertionError):
        assert_error(build_response(422, ERROR_BODY), 422, "Not Found")


def test_error_check_fails_when_the_body_is_not_an_error_body():
    with pytest.raises(ValidationError):
        assert_error(build_response(422, {"message": "Validation Failed"}), 422, "Validation Failed")


def test_error_contains_finds_the_text_inside_the_errors_list():
    body = {**ERROR_BODY, "errors": [{"resource": "Label", "code": "already_exists", "field": "name"}]}

    assert_error_contains(build_response(422, body), 422, "already_exists")


def test_error_contains_reports_the_expected_and_the_actual_status():
    with pytest.raises(AssertionError, match="expected 422, got 404"):
        assert_error_contains(build_response(404, ERROR_BODY), 422, "already_exists")


def test_error_contains_fails_when_the_text_is_missing():
    with pytest.raises(AssertionError, match="'already_exists' not found"):
        assert_error_contains(build_response(422, ERROR_BODY), 422, "already_exists")


# ----------------------------------------------------------------- 204 and pagination
def test_no_content_passes_for_an_empty_204():
    assert_no_content(build_response(status_code=204, headers={"X-GitHub-Request-Id": "AB12"}))


def test_no_content_fails_for_a_200_with_a_body():
    with pytest.raises(AssertionError):
        assert_no_content(build_response(200, {"id": 1}))


def test_pagination_detects_more_pages_from_the_link_header():
    response = build_response(headers={"Link": NEXT_AND_LAST_LINKS})

    assert_has_more_pages(response)
    with pytest.raises(AssertionError):
        assert_is_single_page(response)


def test_pagination_detects_a_single_page_without_link_header():
    response = build_response()

    assert_is_single_page(response)
    with pytest.raises(AssertionError):
        assert_has_more_pages(response)


# ----------------------------------------------------------------- label assertions
class FakeLabelClient:
    """Answers GET with the given status and body and remembers the requested paths."""

    def __init__(self, status_code, body=None):
        self.status_code = status_code
        self.body = body
        self.requested_paths = []

    def get(self, path):
        self.requested_paths.append(path)
        return SimpleNamespace(status_code=self.status_code, json=lambda: self.body)


def test_labels_match_when_only_the_case_of_the_color_differs():
    expected = {"name": "qa-pm-x", "description": "d", "color": "1D76DB"}

    assert_label_matches({**expected, "color": "1d76db"}, expected)


def test_labels_do_not_match_when_the_description_differs(take_soft_failures):
    expected = {"name": "qa-pm-x", "description": "d", "color": "1D76DB"}

    assert_label_matches({**expected, "description": "other"}, expected)

    failures = take_soft_failures()
    assert len(failures) == 1
    assert "label description" in failures[0]


def test_labels_that_differ_in_name_and_color_report_both_differences(take_soft_failures):
    expected = {"name": "qa-pm-x", "description": "d", "color": "1D76DB"}

    assert_label_matches({**expected, "name": "qa-pm-y", "color": "FFFFFF"}, expected)

    failures = take_soft_failures()
    assert len(failures) == 2
    assert "label name" in failures[0]
    assert "label color" in failures[1]


def test_colors_with_different_values_fail(take_soft_failures):
    assert_same_color_ignoring_case("1D76DB", "FFFFFF")

    failures = take_soft_failures()
    assert len(failures) == 1
    assert "label color" in failures[0]


def test_label_can_be_retrieved_checks_status_and_name():
    client = FakeLabelClient(200, {"name": "qa-pm-x"})

    assert_label_can_be_retrieved(client, "qa-pm-x")

    with pytest.raises(AssertionError, match="was not found"):
        assert_label_can_be_retrieved(FakeLabelClient(404), "qa-pm-x")


def test_label_does_not_exist_passes_only_on_404():
    assert_label_does_not_exist(FakeLabelClient(404), "qa-pm-x")

    with pytest.raises(AssertionError, match="still exists"):
        assert_label_does_not_exist(FakeLabelClient(200), "qa-pm-x")


def test_label_path_encodes_spaces_in_the_name():
    assert label_path("good first issue", "/repos/o/r/labels") == "/repos/o/r/labels/good%20first%20issue"


def test_label_path_uses_the_repository_of_the_settings_by_default():
    assert label_path("bug") == f"/repos/{settings.OWNER}/{settings.REPO}/labels/bug"
