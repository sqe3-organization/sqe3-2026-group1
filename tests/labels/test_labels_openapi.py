"""Responses of the Labels endpoints against the official OpenAPI description of GitHub.

They are complementary to the tests that use LABEL_SCHEMA (core/schemas.py): that schema is written by
hand and checks the fields each test needs, while the description checks the type of every field.
A failure here is a finding: either GitHub changed its API or its description is not accurate
(see docs/schema-validation.md).

Known finding: the description declares `archived_by` as nullable next to an `allOf`, which OpenAPI 3.0
validators ignore, so the `null` that GitHub really returns for a label that is not archived is reported
as a mismatch. That one mismatch is excluded; any other mismatch still fails the test.
"""
import re

import pytest

from config.settings import Endpoints
from core import data_factory
from core.schema_validator import check_openapi

LABEL_COLOR = "1D76DB"
NULL_ARCHIVED_BY_MISMATCH = re.compile(r"(^|\.)archived_by: None")


def assert_label_response_matches_openapi(response, openapi_spec_description):
    mismatches = check_openapi(response, openapi_spec_description)
    unexpected_mismatches = [mismatch for mismatch in mismatches if not NULL_ARCHIVED_BY_MISMATCH.search(mismatch)]
    assert not unexpected_mismatches, (
        f"{response.request.method} {response.request.path_url} -> {response.status_code} "
        "does not match the OpenAPI description:\n  - " + "\n  - ".join(unexpected_mismatches)
    )


def test_tc_label_schema_001_verify_that_the_response_of_creating_a_label_matches_the_openapi_description(
    github, label_names_to_clean_up, openapi_spec_description
):
    new_label = {
        "name": data_factory.label_name("tc_label_schema_001"),
        "color": LABEL_COLOR,
        "description": "Temporary label for API testing",
    }
    response = github.post(Endpoints.LABELS, json=new_label)

    assert response.status_code == 201
    label_names_to_clean_up.append(response.json()["name"])
    assert_label_response_matches_openapi(response, openapi_spec_description)


def test_tc_label_schema_002_verify_that_the_response_of_listing_labels_matches_the_openapi_description(
    github, existing_label, openapi_spec_description
):
    response = github.get(Endpoints.LABELS, params={"per_page": 100})

    assert response.status_code == 200
    assert_label_response_matches_openapi(response, openapi_spec_description)


def test_tc_label_schema_003_verify_that_the_response_of_reading_a_label_matches_the_openapi_description(
    github, existing_label, openapi_spec_description
):
    response = github.get(Endpoints.label(existing_label["name"]))

    assert response.status_code == 200
    assert_label_response_matches_openapi(response, openapi_spec_description)


@pytest.mark.negative
def test_tc_label_schema_004_verify_that_the_error_of_a_non_existent_label_matches_the_openapi_description(
    github, openapi_spec_description
):
    response = github.get(Endpoints.label("qa-pm-does-not-exist"))

    assert response.status_code == 404
    assert_label_response_matches_openapi(response, openapi_spec_description)
