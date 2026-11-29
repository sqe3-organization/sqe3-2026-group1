"""Data-driven tests for POST /gists (Create a Gist)."""

import pytest

from config.settings import Endpoints
from core import data_factory, gist_helpers
from core.assertions import (
    assert_common,
    assert_error_contains,
    assert_schema,
)
from core.dataset_loader import dataset_params, resolve_dynamic_values
from core.gist_assertions import assert_gist_matches_post_payload
from core.schemas import GIST_SCHEMA


@pytest.mark.parametrize(
    "case",
    dataset_params("gists/post_valid.json"),
)
def test_create_gist_with_valid_data(case, github, gist_ids_to_clean_up):
    payload = resolve_dynamic_values(case["payload"], case["id"])

    response = github.post(Endpoints.GISTS, json=payload)

    assert response.status_code == case["expected_status"], response.text

    created_gist = response.json()
    gist_ids_to_clean_up.append(created_gist["id"])

    assert_common(response)
    assert_schema(created_gist, GIST_SCHEMA)

    assert_gist_matches_post_payload(created_gist, payload)

    stored_response = gist_helpers.get_gist(
        github,
        created_gist["id"],
    )

    assert stored_response.status_code == 200
    assert_gist_matches_post_payload(stored_response.json(), payload)


@pytest.mark.parametrize(
    "case",
    dataset_params("gists/post_invalid.json"),
)
def test_create_gist_with_invalid_data(case, github):
    payload = resolve_dynamic_values(case["payload"], case["id"])

    response = github.post(Endpoints.GISTS, json=payload)

    assert response.status_code == case["expected_status"], response.text

    assert_error_contains(
        response,
        case["expected_status"],
        case["expected_error"],
    )


@pytest.mark.negative
@pytest.mark.no_token
def test_tc_gist_post_002_verify_that_a_gist_cannot_be_created_without_a_token(
    anonymous,
):
    new_gist = {
        "description": "Must not be created",
        "public": False,
        "files": {
            "hello.txt": {
                "content": data_factory.file_content()
            }
        },
    }

    response = anonymous.post(Endpoints.GISTS, json=new_gist)

    from core.assertions import assert_error

    assert_error(response, 401, "Requires authentication")
