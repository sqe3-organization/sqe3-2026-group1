"""Responses of the Gists endpoints against the official OpenAPI description of GitHub.

They are complementary to the tests that use GIST_SCHEMA (core/schemas.py): that schema is written by
hand and checks the fields each test needs, while the description checks the type of every field.
A failure here is a finding: either GitHub changed its API or its description is not accurate
(see docs/schema-validation.md).
"""
import pytest

from config import settings
from core import gist_helpers
from core.schema_validator import assert_matches_openapi


def test_tc_gist_schema_001_verify_that_the_response_of_creating_a_gist_matches_the_openapi_description(
    post_gist, openapi_spec_description
):
    response = post_gist(gist_helpers.build_payload())

    assert response.status_code == 201
    assert_matches_openapi(response, openapi_spec_description)


def test_tc_gist_schema_002_verify_that_the_response_of_reading_a_gist_matches_the_openapi_description(
    github, existing_gist, openapi_spec_description
):
    response = gist_helpers.get_gist(github, existing_gist["id"])

    assert response.status_code == 200
    assert_matches_openapi(response, openapi_spec_description)


@pytest.mark.negative
def test_tc_gist_schema_003_verify_that_the_error_of_a_non_existent_gist_matches_the_openapi_description(
    github, openapi_spec_description
):
    response = gist_helpers.get_gist(github, settings.NON_EXISTENT_GIST)

    assert response.status_code == 404
    assert_matches_openapi(response, openapi_spec_description)
