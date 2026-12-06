"""Authentication tests for the Gists endpoints.

Each case of data/gists/auth.json names the client (anonymous or invalid_client) and the operation
(create = POST /gists, list = GET /gists) and the error that GitHub must return.
None of them needs GITHUB_TOKEN.
"""

import pytest

from core import gist_helpers
from core.assertions import assert_error
from core.dataset_loader import dataset_params

OPERATIONS = {
    "create": lambda client: gist_helpers.post_gist(client, gist_helpers.build_payload("Must not be created")),
    "list": lambda client: gist_helpers.list_gists(client),
}


@pytest.mark.parametrize("case", dataset_params("gists/auth.json"))
def test_gist_operation_is_rejected_without_valid_credentials(case, request):
    client = request.getfixturevalue(case["client"])

    response = OPERATIONS[case["operation"]](client)

    assert_error(response, case["expected_status"], case["expected_message"])
