"""Responses of the Milestones endpoints against the official OpenAPI description of GitHub.

They are complementary to the tests that use MILESTONE_SCHEMA (core/schemas.py): that schema is written by
hand and checks the fields each test needs, while the description checks the type of every field.
A failure here is a finding: either GitHub changed its API or its description is not accurate
(see docs/schema-validation.md).
"""
import pytest

from config import settings
from config.settings import Endpoints
from core import data_factory
from core.schema_validator import assert_matches_openapi


def test_tc_milestone_schema_001_verify_that_the_response_of_creating_a_milestone_matches_the_openapi_description(
    github, milestone_numbers_to_clean_up, openapi_spec_description
):
    new_milestone = {
        "title": data_factory.milestone_title("tc_milestone_schema_001"),
        "description": "Milestone created by a pytest test",
        "state": "open",
        "due_on": "2026-12-31T00:00:00Z",
    }
    response = github.post(Endpoints.MILESTONES, json=new_milestone)

    assert response.status_code == 201
    milestone_numbers_to_clean_up.append(response.json()["number"])
    assert_matches_openapi(response, openapi_spec_description)


def test_tc_milestone_schema_002_verify_that_the_response_of_listing_milestones_matches_the_openapi_description(
    github, existing_milestone, openapi_spec_description
):
    response = github.get(Endpoints.MILESTONES, params={"state": "all", "per_page": 100})

    assert response.status_code == 200
    assert_matches_openapi(response, openapi_spec_description)


def test_tc_milestone_schema_003_verify_that_the_response_of_reading_a_milestone_matches_the_openapi_description(
    github, existing_milestone, openapi_spec_description
):
    response = github.get(Endpoints.milestone(existing_milestone["number"]))

    assert response.status_code == 200
    assert_matches_openapi(response, openapi_spec_description)


@pytest.mark.negative
def test_tc_milestone_schema_004_verify_that_the_error_of_a_non_existent_milestone_matches_the_openapi_description(
    github, openapi_spec_description
):
    response = github.get(Endpoints.milestone(settings.NON_EXISTENT_MILESTONE))

    assert response.status_code == 404
    assert_matches_openapi(response, openapi_spec_description)
