"""Fixtures used by the Gists tests.
The shared clients (github, anonymous and invalid_client) are defined
in the main tests/conftest.py file.
"""

import time

import pytest

from config import settings
from core import gist_helpers
from core.xdist_worker import is_running_in_xdist_worker


def _test_case_id(request):
    callspec = getattr(request.node, "callspec", None)
    if callspec is not None:
        return callspec.id.split("-")[0].lower()
    return request.node.name.split("_verify")[0].removeprefix("test_")


@pytest.fixture(scope="session", autouse=True)
def remove_leftover_test_gists_before_and_after_session(github):
    """Every xdist worker has its own session, so the sweep would delete Gists that the other workers
    are using. Inside a worker only the fixtures of each test clean up the Gists they created."""
    if is_running_in_xdist_worker():
        yield
        return
    gist_helpers.remove_leftover_gists(github)
    yield
    gist_helpers.remove_leftover_gists(github)


@pytest.fixture(autouse=True)
def pause_between_tests(request):
    yield
    if "github" in request.fixturenames and settings.TOKEN:
        time.sleep(settings.GIST_PAUSE_SECONDS)


@pytest.fixture
def gist_ids_to_clean_up(github):
    ids = []
    yield ids
    gist_helpers.cleanup_gists(github, ids)


@pytest.fixture
def post_gist(github, gist_ids_to_clean_up):
    def post(payload, client=None):
        response = gist_helpers.post_gist(client or github, payload)
        if response.status_code == 201:
            gist_ids_to_clean_up.append(response.json()["id"])
        return response

    return post


@pytest.fixture
def existing_gist(github, gist_ids_to_clean_up, request):
    gist = gist_helpers.create_gist(github, _test_case_id(request))
    gist_ids_to_clean_up.append(gist["id"])
    return gist


@pytest.fixture
def existing_public_gist(github, gist_ids_to_clean_up, request):
    gist = gist_helpers.create_gist(
        github,
        _test_case_id(request),
        files=gist_helpers.build_files("public.txt"),
        public=True
    )
    gist_ids_to_clean_up.append(gist["id"])
    return gist


@pytest.fixture
def deleted_gist(github, existing_gist):
    response = gist_helpers.delete_gist(github, existing_gist["id"])
    assert response.status_code == 204, (
        f"Precondition failed: could not delete the Gist ({response.status_code})"
    )
    return existing_gist
