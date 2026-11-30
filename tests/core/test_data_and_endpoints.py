"""Unit tests of the test data factory, the endpoints and the JSON schemas (layer 1, core).

The cleanup of every module finds its leftovers by the qa-pm- prefix, so the names created by
the data factory must always carry it. The endpoints and schemas are checked with fixed values.
"""
import re

import pytest
from jsonschema import ValidationError, validate

from config import settings
from config.settings import Endpoints
from core import data_factory
from core.schemas import ERROR_SCHEMA, ISSUE_SCHEMA, REPO_SCHEMA

pytestmark = pytest.mark.no_token

GITHUB_LABEL_NAME_LIMIT = 50
LONGEST_TEST_CASE_ID = "TC_MILESTONE_PATCH_VALIDATION_010"


# ----------------------------------------------------------------- data factory
def test_short_id_removes_the_tc_prefix_and_uses_hyphens():
    assert data_factory._short_id("TC_LABEL_POST_001") == "label-post-001"  # pylint: disable=protected-access


@pytest.mark.parametrize(
    "build_name",
    [data_factory.label_name, data_factory.milestone_title, data_factory.gist_description],
    ids=["label", "milestone", "gist"],
)
def test_every_resource_name_starts_with_the_cleanup_prefix(build_name):
    assert build_name("TC_LABEL_POST_001").startswith("qa-pm-label-post-001-")


def test_repository_names_use_the_prefix_from_the_settings():
    assert data_factory.repo_name("TC_REPO_POST_001").startswith(f"{settings.TEST_REPO_PREFIX}repo-post-001-")


def test_two_names_for_the_same_test_case_never_collide():
    names = {data_factory.label_name("TC_LABEL_POST_001") for _ in range(50)}

    assert len(names) == 50


def test_names_end_with_a_six_character_hex_suffix():
    assert re.fullmatch(r"qa-pm-label-post-001-[0-9a-f]{6}", data_factory.label_name("TC_LABEL_POST_001"))


def test_label_names_stay_under_the_github_limit_for_a_long_test_case_id():
    assert len(data_factory.label_name(LONGEST_TEST_CASE_ID)) <= GITHUB_LABEL_NAME_LIMIT


def test_issue_titles_start_with_the_test_case_id():
    assert data_factory.issue_title("TC_ISS_POST_001").startswith("TC_ISS_POST_001 - ")


@pytest.mark.parametrize("length", [0, 1, 256])
def test_long_text_and_description_have_the_exact_length(length):
    assert len(data_factory.long_text(length)) == length
    assert len(data_factory.description(length)) == length


def test_random_texts_are_not_empty():
    assert data_factory.issue_body()
    assert data_factory.file_content()


# ----------------------------------------------------------------- endpoints
def test_issue_endpoints_point_to_the_test_repository():
    base = f"/repos/{settings.OWNER}/{settings.REPO}"

    assert Endpoints.ISSUES == f"{base}/issues"
    assert Endpoints.issue(7) == f"{base}/issues/7"
    assert Endpoints.issue_lock(7) == f"{base}/issues/7/lock"


def test_label_endpoint_encodes_special_characters():
    assert Endpoints.label("type: bug/ui").endswith("/labels/type%3A%20bug%2Fui")


def test_other_endpoints_are_built_with_their_identifier():
    assert Endpoints.milestone(3).endswith("/milestones/3")
    assert Endpoints.gist("abc123") == "/gists/abc123"
    assert Endpoints.repository("qa-pm-x") == f"/repos/{settings.OWNER}/qa-pm-x"


# ----------------------------------------------------------------- schemas
VALID_ISSUE = {
    "id": 1,
    "number": 7,
    "title": "TC_ISS_POST_001 - Title",
    "body": None,
    "state": "open",
    "state_reason": None,
    "user": {"login": "lucasgabrieldls"},
    "labels": [],
    "assignees": [],
    "locked": False,
    "created_at": "2026-11-29T12:00:00Z",
    "html_url": "https://github.com/o/r/issues/7",
}


def test_a_valid_issue_passes_the_issue_schema():
    validate(instance=VALID_ISSUE, schema=ISSUE_SCHEMA)


@pytest.mark.parametrize(
    "field, wrong_value",
    [("state", "deleted"), ("number", "7"), ("locked", "no"), ("user", {})],
    ids=["state-outside-enum", "number-as-text", "locked-as-text", "user-without-login"],
)
def test_the_issue_schema_rejects_wrong_values(field, wrong_value):
    with pytest.raises(ValidationError):
        validate(instance={**VALID_ISSUE, field: wrong_value}, schema=ISSUE_SCHEMA)


def test_the_issue_schema_rejects_a_missing_required_field():
    issue_without_title = {key: value for key, value in VALID_ISSUE.items() if key != "title"}

    with pytest.raises(ValidationError):
        validate(instance=issue_without_title, schema=ISSUE_SCHEMA)


def test_the_error_schema_needs_message_and_documentation_url():
    validate(instance={"message": "Not Found", "documentation_url": "https://docs.github.com"}, schema=ERROR_SCHEMA)

    with pytest.raises(ValidationError):
        validate(instance={"message": "Not Found"}, schema=ERROR_SCHEMA)


def test_the_repository_schema_rejects_private_as_text():
    repository = {
        "id": 1, "name": "x", "full_name": "o/x", "html_url": "https://github.com/o/x",
        "created_at": "2026-11-29T12:00:00Z", "private": "false",
    }

    with pytest.raises(ValidationError):
        validate(instance=repository, schema=REPO_SCHEMA)
