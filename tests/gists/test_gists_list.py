"""Tests for GET /gists (List gists) and GET /gists/public (List public gists).

The cases are in data/gists/list.json: the client, the endpoint, the query parameters and the
expected size of the list. 
"""

import pytest

from config.settings import Endpoints
from core import gist_helpers
from core.assertions import assert_common, assert_schema
from core.dataset_loader import dataset_params
from core.schemas import GIST_SCHEMA


@pytest.mark.parametrize("case", dataset_params("gists/list.json"))
def test_list_gists(case, request):
    client = request.getfixturevalue(case["client"])
    existing_gist = request.getfixturevalue("existing_gist") if case["needs_existing_gist"] else None
    expected = case["expected"]

    response = gist_helpers.list_gists(client, getattr(Endpoints, case["endpoint"]), case["params"])

    assert response.status_code == 200, response.text
    assert_common(response)
    items = response.json()

    assert isinstance(items, list)
    assert len(items) <= expected["max_items"]
    assert len(items) >= expected.get("min_items", 0)
    for item in items:
        assert_schema(item, GIST_SCHEMA)
    if expected.get("contains_existing_gist"):
        assert existing_gist["id"] in [item["id"] for item in items]
