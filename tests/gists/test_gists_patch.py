"""Data-driven tests for PATCH /gists/{gist_id}."""

import pytest

from config import settings
from core import gist_helpers
from core.assertions import assert_common, assert_error, assert_schema
from core.dataset_loader import dataset_params, resolve_dynamic_values
from core.gist_assertions import assert_gist_matches_patch_payload
from core.schemas import GIST_SCHEMA


@pytest.mark.parametrize(
    "case",
    dataset_params("gists/patch_valid.json"),
)
def test_patch_gist_with_valid_payload(case, github, existing_gist):
    precondition_steps, payload = resolve_dynamic_values(
        case["steps"],
        case["id"],
    )

    files_before = set(existing_gist["files"])

    for step in precondition_steps:
        step_response = gist_helpers.patch_gist(
            github,
            existing_gist["id"],
            step,
        )

        assert step_response.status_code == 200, (
            f"Precondition failed: PATCH {step} returned "
            f"{step_response.status_code}"
        )

        assert_gist_matches_patch_payload(
            step_response.json(),
            step,
            files_before,
        )

        files_before = set(step_response.json()["files"])

    response = gist_helpers.patch_gist(
        github,
        existing_gist["id"],
        payload,
    )

    assert response.status_code == 200, response.text
    assert_common(response)
    assert_schema(response.json(), GIST_SCHEMA)
    assert response.json()["id"] == existing_gist["id"]

    assert_gist_matches_patch_payload(
        response.json(),
        payload,
        files_before,
    )

    stored_response = gist_helpers.get_gist(
        github,
        existing_gist["id"],
    )

    assert stored_response.status_code == 200

    assert_gist_matches_patch_payload(
        stored_response.json(),
        payload,
        files_before,
    )


@pytest.mark.negative
def test_tc_gist_patch_007_verify_that_a_non_existent_gist_cannot_be_updated(
    github,
):
    response = gist_helpers.patch_gist(
        github,
        settings.NON_EXISTENT_GIST,
        {"description": "Does not exist"},
    )

    assert_error(response, 404, "Not Found")
