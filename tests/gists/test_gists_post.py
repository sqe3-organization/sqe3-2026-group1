"""Tests for POST /gists (Create a Gist).

The payloads and the expected status of the cases are in data/gists/post_valid.json and
data/gists/post_invalid.json.
"""

import pytest

from core import gist_helpers
from core.assertions import assert_common, assert_error_contains, assert_schema
from core.dataset_loader import dataset_params, resolve_dynamic_values
from core.gist_assertions import assert_gist_matches_post_payload
from core.schemas import GIST_SCHEMA


@pytest.mark.parametrize("case", dataset_params("gists/post_valid.json"))
def test_post_gist_with_valid_payload(case, github, post_gist):
    payload = resolve_dynamic_values(case["payload"], case["id"])

    response = post_gist(payload)

    assert response.status_code == 201, response.text
    created_gist = response.json()

    assert_common(response)
    assert_schema(created_gist, GIST_SCHEMA)
    assert_gist_matches_post_payload(created_gist, payload)

    stored_response = gist_helpers.get_gist(github, created_gist["id"])

    assert stored_response.status_code == 200
    assert_gist_matches_post_payload(stored_response.json(), payload)


@pytest.mark.parametrize("case", dataset_params("gists/post_invalid.json"))
def test_post_gist_with_invalid_payload(case, post_gist):
    payload = resolve_dynamic_values(case["payload"], case["id"])

    response = post_gist(payload)

    assert_error_contains(response, case["expected_status"], case["expected_text"])
