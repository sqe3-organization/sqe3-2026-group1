"""Unit tests of core/schemas.py and of the rule that skips API tests without a token.

The reusable checks (assert_common, assert_error...) are tested in test_assertions.py.
"""
import jsonschema
import pytest

from core import assertions, schemas
from core.classification import requires_token

pytestmark = pytest.mark.no_token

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
