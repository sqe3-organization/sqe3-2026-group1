"""Unit tests of core/assertions.py, core/schemas.py and core/label_assertions.py."""
import jsonschema
import pytest

from core import assertions, label_assertions, schemas
from core.classification import requires_token

pytestmark = pytest.mark.no_token

ERROR_BODY = {"message": "Not Found", "documentation_url": "https://docs.github.com"}


# ----------------------------------------------------------------- assertions
def test_assert_common_accepts_a_fast_json_response_with_request_id(make_response):
    assertions.assert_common(make_response(200, {"a": 1}))


def test_assert_common_accepts_a_204_without_content_type(make_response):
    assertions.assert_common(make_response(204))


@pytest.mark.parametrize(
    "kwargs",
    [{"elapsed_ms": 999999}, {"headers": {"Content-Type": "text/html"}}],
    ids=["too_slow", "not_json"],
)
def test_assert_common_rejects_a_slow_or_non_json_response(make_response, kwargs):
    with pytest.raises(AssertionError):
        assertions.assert_common(make_response(200, {"a": 1}, **kwargs))


def test_assert_common_requires_the_request_id_header(make_response):
    response = make_response(200, {"a": 1})
    del response.headers["X-GitHub-Request-Id"]

    with pytest.raises(AssertionError):
        assertions.assert_common(response)


def test_assert_error_checks_status_message_and_schema(make_response):
    assertions.assert_error(make_response(404, ERROR_BODY), 404, "Not Found")


@pytest.mark.parametrize(
    "response_args, status, message",
    [((404, ERROR_BODY), 401, "Not Found"), ((404, ERROR_BODY), 404, "Bad credentials"),
     ((404, {"message": "Not Found"}), 404, "Not Found")],
    ids=["wrong_status", "wrong_message", "body_breaks_the_error_schema"],
)
def test_assert_error_fails_when_something_does_not_match(make_response, response_args, status, message):
    with pytest.raises((AssertionError, jsonschema.ValidationError)):
        assertions.assert_error(make_response(*response_args), status, message)


def test_assert_error_contains_finds_the_text_anywhere_in_the_body(make_response):
    body = {**ERROR_BODY, "message": "Validation Failed", "errors": [{"field": "files"}]}

    assertions.assert_error_contains(make_response(422, body), 422, "files")
    with pytest.raises(AssertionError):
        assertions.assert_error_contains(make_response(422, body), 422, "content")


def test_assert_schema_reports_the_invalid_field():
    with pytest.raises(jsonschema.ValidationError, match="id"):
        assertions.assert_schema({"id": "not an int"}, {"type": "object", "properties": {"id": {"type": "integer"}}})


def test_assert_no_content_requires_204_and_an_empty_body(make_response):
    assertions.assert_no_content(make_response(204))
    with pytest.raises(AssertionError):
        assertions.assert_no_content(make_response(200, {}))


def test_pagination_assertions_read_the_link_header(make_response):
    paged = make_response(200, [], headers={"Link": '<http://x?page=2>; rel="next", <http://x?page=5>; rel="last"'})
    single = make_response(200, [])

    assertions.assert_has_more_pages(paged)
    assertions.assert_is_single_page(single)
    with pytest.raises(AssertionError):
        assertions.assert_has_more_pages(single)
    with pytest.raises(AssertionError):
        assertions.assert_is_single_page(paged)


# ----------------------------------------------------------------- schemas
SCHEMA_NAMES = [name for name in dir(schemas) if name.endswith("_SCHEMA")]


@pytest.mark.parametrize("name", SCHEMA_NAMES)
def test_every_schema_of_the_framework_is_a_valid_json_schema(name):
    jsonschema.Draft202012Validator.check_schema(getattr(schemas, name))


def test_the_framework_has_a_schema_for_every_resource_it_tests():
    assert {"ISSUE", "LABEL", "MILESTONE", "GIST", "REPO", "ERROR"} <= {n.removesuffix("_SCHEMA") for n in SCHEMA_NAMES}


def test_gist_schema_rejects_a_gist_without_files():
    gist = {"id": "1", "url": "u", "html_url": "h", "public": False, "description": None}

    with pytest.raises(jsonschema.ValidationError):
        assertions.assert_schema(gist, schemas.GIST_SCHEMA)


# ----------------------------------------------------------------- label_assertions
def test_label_matches_ignores_the_case_of_the_color():
    label = {"name": "n", "description": "d", "color": "1D76DB"}

    label_assertions.assert_label_matches({**label, "color": "1d76db"}, label)
    with pytest.raises(AssertionError):
        label_assertions.assert_label_matches({**label, "name": "other"}, label)


def test_label_path_encodes_the_name_and_accepts_another_base_path():
    assert label_assertions.label_path("bug fix").endswith("/labels/bug%20fix")
    assert label_assertions.label_path("a b", "/repos/o/r/labels") == "/repos/o/r/labels/a%20b"


def test_label_existence_checks_use_the_status_code(fake_client, make_response):
    client = fake_client(make_response(200, {"name": "x"}), make_response(404, ERROR_BODY), make_response(200, {}))

    label_assertions.assert_label_can_be_retrieved(client, "x")
    label_assertions.assert_label_does_not_exist(client, "x")
    with pytest.raises(AssertionError, match="still exists"):
        label_assertions.assert_label_does_not_exist(client, "x")


# ----------------------------------------------------------------- classification.requires_token
@pytest.mark.parametrize(
    "path, markers, expected",
    [
        ("tests/gists/test_gists_post.py", set(), True),
        ("tests/gists/test_gists_auth.py", {"no_token"}, False),
        ("tests/core/test_logger.py", set(), False),
        ("tests/poc/test_poc_requests.py", set(), False),
    ],
    ids=["api_test", "api_test_marked_no_token", "framework_unit_test", "poc"],
)
def test_requires_token_only_for_api_tests_that_are_not_marked_no_token(path, markers, expected):
    assert requires_token(markers, path) is expected
