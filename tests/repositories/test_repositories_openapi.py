"""Responses of the Repositories endpoints against the official OpenAPI description of GitHub.

They are complementary to the tests that use REPO_SCHEMA (core/schemas.py): that schema is written by
hand and checks the fields each test needs, while the description checks the type of every field.
A failure here is a finding: either GitHub changed its API or its description is not accurate
(see docs/schema-validation.md).

Known finding: with API version 2026-03-10, GitHub omits the deprecated `has_downloads` field from
repository items returned by `GET /user/repos`, while the pinned OpenAPI description still declares
`has_downloads` as required on the `repository` schema. That one mismatch is excluded; any other
mismatch still fails the test.
"""
import re

import pytest

from config import settings
from config.settings import Endpoints
from core.schema_validator import check_openapi

MISSING_HAS_DOWNLOADS_MISMATCH = re.compile(r"'has_downloads' is a required property")


def assert_repo_response_matches_openapi(response, openapi_spec_description):
    mismatches = check_openapi(response, openapi_spec_description)
    unexpected_mismatches = [
        mismatch for mismatch in mismatches if not MISSING_HAS_DOWNLOADS_MISMATCH.search(mismatch)
    ]
    assert not unexpected_mismatches, (
        f"{response.request.method} {response.request.path_url} -> {response.status_code} "
        "does not match the OpenAPI description:\n  - " + "\n  - ".join(unexpected_mismatches)
    )


def test_tc_repo_schema_001_verify_that_the_response_of_reading_a_repository_matches_the_openapi_description(
    github, read_repo_path, openapi_spec_description
):
    response = github.get(read_repo_path)

    assert response.status_code == 200
    assert_repo_response_matches_openapi(response, openapi_spec_description)


def test_tc_repo_schema_002_verify_that_the_response_of_listing_user_repositories_matches_the_openapi_description(
    github, openapi_spec_description
):
    response = github.get(Endpoints.USER_REPOS, params={"per_page": 10})

    assert response.status_code == 200
    assert_repo_response_matches_openapi(response, openapi_spec_description)


def test_tc_repo_schema_003_verify_that_the_response_of_reading_repository_languages_matches_the_openapi_description(
    github, read_repo_path, openapi_spec_description
):
    response = github.get(f"{read_repo_path}/languages")

    assert response.status_code == 200
    assert_repo_response_matches_openapi(response, openapi_spec_description)


@pytest.mark.negative
def test_tc_repo_schema_004_verify_that_the_error_of_a_non_existent_repository_matches_the_openapi_description(
    github, openapi_spec_description
):
    response = github.get(Endpoints.repository(settings.NON_EXISTENT_REPO))

    assert response.status_code == 404
    assert_repo_response_matches_openapi(response, openapi_spec_description)
