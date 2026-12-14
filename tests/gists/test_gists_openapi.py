"""Responses of the Gists endpoints against the official OpenAPI description of GitHub.

They are complementary to the tests that use GIST_SCHEMA (core/schemas.py): that schema is written by
hand and checks the fields each test needs, while the description checks the type of every field.
A failure here is a finding: either GitHub changed its API or its description is not accurate
(see docs/schema-validation.md). A known and accepted finding goes to KNOWN_MISMATCHES in
core/schema_validator.py, with the reason.

What is covered:
- every operation of the Gists CRUD (create, read, update, delete) and both lists, one test each;
- the payloads of data/gists/post_valid.json and patch_valid.json, so every valid case of the datasets
  also has its response checked;
- the error responses (401, 404, 422), checked against the schema of the operation or, when the
  description does not list that status for the operation (401), against the common error schema.
"""

import pytest

from config import settings
from config.settings import Endpoints
from core import gist_helpers
from core.dataset_loader import dataset_params, resolve_dynamic_values
from core.schema_validator import assert_error_matches_openapi, assert_matches_openapi


def openapi_params(dataset):
    """The cases of a dataset with their own ids (openapi-TC_GIST_POST_001), without the markers of the
    dataset: these tests are not smoke or boundary tests, and they must not be selected by `-k POST_001`."""
    return [pytest.param(param.values[0], id=f"openapi-{param.id.split('-')[0]}") for param in dataset_params(dataset)]


# ----------------------------------------------------------------- one test per operation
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


def test_tc_gist_schema_004_verify_that_the_response_of_updating_a_gist_matches_the_openapi_description(
    github, existing_gist, openapi_spec_description
):
    response = gist_helpers.patch_gist(github, existing_gist["id"], {"description": "Updated for the schema check"})

    assert response.status_code == 200
    assert_matches_openapi(response, openapi_spec_description)


def test_tc_gist_schema_005_verify_that_the_response_of_deleting_a_gist_matches_the_openapi_description(
    github, existing_gist, openapi_spec_description
):
    response = gist_helpers.delete_gist(github, existing_gist["id"])

    assert response.status_code == 204
    assert_matches_openapi(response, openapi_spec_description)


def test_tc_gist_schema_006_verify_that_the_response_of_listing_the_gists_of_the_user_matches_the_openapi_description(
    github, existing_gist, openapi_spec_description
):
    response = gist_helpers.list_gists(github, params={"per_page": 5})

    assert response.status_code == 200
    assert_matches_openapi(response, openapi_spec_description)


def test_tc_gist_schema_007_verify_that_the_response_of_listing_the_public_gists_matches_the_openapi_description(
    github, openapi_spec_description
):
    response = gist_helpers.list_gists(github, Endpoints.PUBLIC_GISTS, {"per_page": 3})

    assert response.status_code == 200
    assert_matches_openapi(response, openapi_spec_description)


# ----------------------------------------------------------------- every valid case of the datasets
@pytest.mark.parametrize("case", openapi_params("gists/post_valid.json"))
def test_the_response_of_creating_a_gist_matches_the_openapi_description_for_every_valid_payload(
    case, post_gist, openapi_spec_description
):
    response = post_gist(resolve_dynamic_values(case["payload"], case["id"]))

    assert response.status_code == 201
    assert_matches_openapi(response, openapi_spec_description)


@pytest.mark.parametrize("case", openapi_params("gists/patch_valid.json"))
def test_the_response_of_updating_a_gist_matches_the_openapi_description_for_every_valid_payload(
    case, github, existing_gist, openapi_spec_description
):
    for step in resolve_dynamic_values(case["steps"], case["id"]):
        response = gist_helpers.patch_gist(github, existing_gist["id"], step)

        assert response.status_code == 200
        assert_matches_openapi(response, openapi_spec_description)


# ----------------------------------------------------------------- error responses
@pytest.mark.negative
@pytest.mark.parametrize("case", openapi_params("gists/post_invalid.json"))
def test_the_422_error_of_creating_an_invalid_gist_matches_the_openapi_description(
    case, post_gist, openapi_spec_description
):
    response = post_gist(resolve_dynamic_values(case["payload"], case["id"]))

    assert response.status_code == case["expected_status"]
    assert_error_matches_openapi(response, openapi_spec_description)


@pytest.mark.negative
@pytest.mark.no_token
def test_tc_gist_schema_008_verify_that_the_401_of_creating_a_gist_without_a_token_matches_the_error_schema(
    anonymous, openapi_spec_description
):
    response = gist_helpers.post_gist(anonymous, gist_helpers.build_payload("Must not be created"))

    assert response.status_code == 401
    assert_error_matches_openapi(response, openapi_spec_description)


@pytest.mark.negative
@pytest.mark.no_token
def test_tc_gist_schema_009_verify_that_the_401_of_listing_the_gists_with_an_invalid_token_matches_the_error_schema(
    invalid_client, openapi_spec_description
):
    response = gist_helpers.list_gists(invalid_client)

    assert response.status_code == 401
    assert_error_matches_openapi(response, openapi_spec_description)


@pytest.mark.negative
def test_tc_gist_schema_010_verify_that_the_404_of_updating_a_non_existent_gist_matches_the_openapi_description(
    github, openapi_spec_description
):
    response = gist_helpers.patch_gist(github, settings.NON_EXISTENT_GIST, {"description": "Does not exist"})

    assert response.status_code == 404
    assert_error_matches_openapi(response, openapi_spec_description)


@pytest.mark.negative
def test_tc_gist_schema_011_verify_that_the_404_of_deleting_a_non_existent_gist_matches_the_openapi_description(
    github, openapi_spec_description
):
    response = gist_helpers.delete_gist(github, settings.NON_EXISTENT_GIST)

    assert response.status_code == 404
    assert_error_matches_openapi(response, openapi_spec_description)
