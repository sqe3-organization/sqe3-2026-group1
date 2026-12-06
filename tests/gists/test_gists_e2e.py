"""E2E flow of a Gist: star, history, revisions and forks (Lab 6, Activity 1).

Written to raise the API coverage measured by core/api_coverage.py: before it, no test used the
star, commits, revision, forks or "list" operations of the Gists API.
"""
import pytest

from config import settings
from config.settings import Endpoints
from core import data_factory
from core.assertions import assert_schema
from core.issue_helpers import wait_until
from core.schemas import ERROR_SCHEMA, GIST_SCHEMA


def star_path(gist_id):
    return f"{Endpoints.gist(gist_id)}/star"


def ids_of(response):
    return {gist["id"] for gist in response.json()}


@pytest.mark.e2e
def test_tc_gist_e2e_001_verify_the_star_history_and_revisions_of_a_gist(github, existing_gist):
    gist_id = existing_gist["id"]

    # Step 01 - a new gist is not starred
    assert github.get(star_path(gist_id)).status_code == 404

    # Step 02 - star it, then it is starred and listed in /gists/starred
    assert github.put(star_path(gist_id)).status_code == 204
    assert github.get(star_path(gist_id)).status_code == 204
    assert wait_until(lambda: gist_id in ids_of(github.get(f"{Endpoints.GISTS}/starred", params={"per_page": 100})))

    # Step 03 - edit one file, which creates a second revision
    first_file = next(iter(existing_gist["files"]))
    new_content = data_factory.file_content()
    updated = github.patch(Endpoints.gist(gist_id), json={"files": {first_file: {"content": new_content}}})
    assert updated.status_code == 200

    # Step 04 - the history has two commits, the newest first
    commits = github.get(f"{Endpoints.gist(gist_id)}/commits", params={"per_page": 10})
    assert commits.status_code == 200
    assert len(commits.json()) == 2
    newest_version, first_version = (commit["version"] for commit in commits.json())

    # Step 05 - each revision keeps its own content
    old_revision = github.get(f"{Endpoints.gist(gist_id)}/{first_version}")
    assert old_revision.status_code == 200
    assert_schema(old_revision.json(), GIST_SCHEMA)
    assert old_revision.json()["files"][first_file]["content"] == existing_gist["files"][first_file]["content"]
    new_revision = github.get(f"{Endpoints.gist(gist_id)}/{newest_version}")
    assert new_revision.json()["files"][first_file]["content"] == new_content

    # Step 06 - nobody forked it
    forks = github.get(f"{Endpoints.gist(gist_id)}/forks", params={"per_page": 10})
    assert forks.status_code == 200
    assert forks.json() == []

    # Step 07 - the owner cannot fork their own gist
    own_fork = github.post(f"{Endpoints.gist(gist_id)}/forks")
    assert own_fork.status_code == 422
    assert_schema(own_fork.json(), ERROR_SCHEMA)

    # Step 08 - unstar it
    assert github.delete(star_path(gist_id)).status_code == 204
    assert github.get(star_path(gist_id)).status_code == 404

    # Step 09 - it is in the lists of the user
    assert gist_id in ids_of(github.get(Endpoints.GISTS, params={"per_page": 100}))
    users_gists = github.get(f"/users/{settings.OWNER}/gists", params={"per_page": 100})
    assert users_gists.status_code == 200


@pytest.mark.e2e
@pytest.mark.negative
def test_tc_gist_e2e_002_verify_the_star_and_history_of_a_gist_that_does_not_exist(github):
    missing = settings.NON_EXISTENT_GIST

    assert github.put(star_path(missing)).status_code == 404
    assert github.delete(star_path(missing)).status_code == 404
    assert github.get(f"{Endpoints.gist(missing)}/commits").status_code == 404
    assert github.get(f"{Endpoints.gist(missing)}/forks").status_code == 404
    response = github.post(f"{Endpoints.gist(missing)}/forks")
    assert response.status_code == 404
    assert_schema(response.json(), ERROR_SCHEMA)


@pytest.mark.e2e
@pytest.mark.no_token
def test_tc_gist_e2e_003_verify_that_the_starred_gists_need_authentication(anonymous):
    response = anonymous.get(f"{Endpoints.GISTS}/starred")
    assert response.status_code == 401
    assert_schema(response.json(), ERROR_SCHEMA)


@pytest.mark.e2e
def test_tc_gist_e2e_004_verify_the_exploration_of_the_public_gists_of_a_user(github):
    """Read-only flow: it works with any token, also with a fine-grained one without the Gists permission."""
    # Step 01 - the public gists of a user
    users_gists = github.get(f"/users/{settings.PUBLIC_OWNER}/gists", params={"per_page": 5, "page": 1})
    assert users_gists.status_code == 200
    gist = users_gists.json()[0]
    assert gist["owner"]["login"] == settings.PUBLIC_OWNER

    # Step 02 - the gist, its history and its first revision
    detail = github.get(Endpoints.gist(gist["id"]))
    assert detail.status_code == 200
    assert_schema(detail.json(), GIST_SCHEMA)
    commits = github.get(f"{Endpoints.gist(gist['id'])}/commits", params={"per_page": 100})
    assert commits.status_code == 200
    first_version = commits.json()[-1]["version"]
    revision = github.get(f"{Endpoints.gist(gist['id'])}/{first_version}")
    assert revision.status_code == 200
    assert revision.json()["id"] == gist["id"]

    # Step 03 - its forks belong to other users
    forks = github.get(f"{Endpoints.gist(gist['id'])}/forks", params={"per_page": 5})
    assert forks.status_code == 200
    assert all(fork["owner"]["login"] != settings.PUBLIC_OWNER for fork in forks.json())

    # Step 04 - the authenticated user did not star it
    assert github.get(star_path(gist["id"])).status_code == 404

    # Step 05 - the public timeline accepts the since filter
    public = github.get(Endpoints.PUBLIC_GISTS, params={"since": "2026-01-01T00:00:00Z", "per_page": 5})
    assert public.status_code == 200
    assert all(item["public"] for item in public.json())
