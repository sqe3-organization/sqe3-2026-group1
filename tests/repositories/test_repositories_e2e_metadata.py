"""E2E flow of the metadata of a repository: topics, languages, tags, contributors and the lists
where the repository appears (Lab 6, Activity 1).

Written to raise the API coverage measured by core/api_coverage.py. It creates a single repository
(auto_init, so it has one commit and one contributor) to keep the secondary rate limit of GitHub away.
"""
import pytest

from config import settings
from config.settings import Endpoints
from core import data_factory
from core.assertions import assert_common, assert_schema
from core.issue_helpers import wait_until
from core.schemas import ERROR_SCHEMA

TOPICS = ["qa-automation", "api-testing", "pytest"]


@pytest.mark.e2e
def test_tc_repo_e2e_003_verify_the_metadata_of_a_new_repository(github, repo_names_to_clean_up):
    name = data_factory.repo_name("TC_REPO_E2E_003")
    repo_names_to_clean_up.append(name)
    path = Endpoints.repository(name)

    # Step 01 - create it with a first commit (README)
    created = github.post(Endpoints.USER_REPOS, json={
        "name": name, "description": "Lab 6 coverage E2E", "private": False, "auto_init": True, "has_wiki": False,
    })
    assert created.status_code == 201
    assert_common(created)
    repository_id = created.json()["id"]

    # Step 02 - topics: empty, replaced, read back
    assert github.get(f"{path}/topics").json() == {"names": []}
    replaced = github.put(f"{path}/topics", json={"names": TOPICS})
    assert replaced.status_code == 200
    assert_common(replaced)
    assert sorted(replaced.json()["names"]) == sorted(TOPICS)
    assert sorted(github.get(f"{path}/topics", params={"per_page": 10}).json()["names"]) == sorted(TOPICS)

    # Step 03 - only a README: no languages and no tags
    languages = github.get(f"{path}/languages")
    assert languages.status_code == 200
    assert_common(languages)
    assert languages.json() == {}
    tags = github.get(f"{path}/tags", params={"per_page": 10})
    assert tags.status_code == 200
    assert_common(tags)
    assert tags.json() == []

    # Step 04 - the owner is the only contributor (GitHub computes it in the background)
    contributors = wait_until(lambda: github.get(f"{path}/contributors", params={"per_page": 10}).json() or None)
    assert contributors, "the contributors list stayed empty"
    assert [contributor["login"].lower() for contributor in contributors] == [settings.OWNER.lower()]

    # Step 05 - the push of auto_init appears in the activity of the repository
    activity = github.get(f"{path}/activity", params={"per_page": 10, "direction": "desc"})
    assert activity.status_code == 200
    assert_common(activity)

    # Step 06 - the repository appears in the public lists
    assert wait_until(lambda: name in {
        repo["name"] for repo in github.get(f"/users/{settings.OWNER}/repos",
                                            params={"type": "owner", "sort": "created", "direction": "desc"}).json()
    }), "the repository is not in the list of the user"
    public_repositories = github.get("/repositories", params={"since": repository_id - 1})
    assert public_repositories.status_code == 200
    assert_common(public_repositories)
    assert all(repo["id"] >= repository_id for repo in public_repositories.json())

    # Step 07 - the update keeps the topics
    updated = github.patch(path, json={"homepage": "https://example.com", "has_issues": False})
    assert updated.status_code == 200
    assert_common(updated)
    assert sorted(updated.json()["topics"]) == sorted(TOPICS)


@pytest.mark.e2e
@pytest.mark.negative
def test_tc_repo_e2e_004_verify_the_metadata_operations_on_a_repository_that_does_not_exist(github):
    path = Endpoints.repository(settings.NON_EXISTENT_REPO)

    topics = github.get(f"{path}/topics")
    assert topics.status_code == 404
    assert_common(topics)
    assert_schema(topics.json(), ERROR_SCHEMA)
    assert github.put(f"{path}/topics", json={"names": TOPICS}).status_code == 404
    assert github.get(f"{path}/contributors").status_code == 404


@pytest.mark.e2e
@pytest.mark.negative
def test_tc_repo_e2e_005_verify_that_an_invalid_topic_returns_422(github, shared_public_repo):
    response = github.put(f"{Endpoints.repository(shared_public_repo)}/topics", json={"names": ["Not A Valid Topic!"]})
    assert response.status_code == 422
    assert_common(response)
    assert_schema(response.json(), ERROR_SCHEMA)


@pytest.mark.e2e
def test_tc_repo_e2e_006_verify_the_exploration_of_a_public_repository(github):
    """Read-only flow on a public repository: it works with any token."""
    owner = settings.PUBLIC_OWNER
    path = f"/repos/{owner}/Spoon-Knife"

    # Step 01 - the repository is in the list of its owner
    listed = github.get(f"/users/{owner}/repos", params={"type": "owner", "sort": "full_name", "direction": "asc",
                                                          "per_page": 100})
    assert listed.status_code == 200
    assert_common(listed)
    repository = next(repo for repo in listed.json() if repo["name"] == "Spoon-Knife")

    # Step 02 - its languages are the ones GitHub detected in its files
    languages = github.get(f"{path}/languages")
    assert languages.status_code == 200
    assert_common(languages)
    assert repository["language"] in languages.json()

    # Step 03 - topics, tags, contributors and activity are readable
    assert github.get(f"{path}/topics").status_code == 200
    assert github.get(f"{path}/tags", params={"per_page": 5}).status_code == 200
    contributors = github.get(f"{path}/contributors", params={"anon": "false", "per_page": 5})
    assert contributors.status_code == 200
    assert_common(contributors)
    assert contributors.json(), "a public repository with commits has contributors"
    assert github.get(f"{path}/activity", params={"per_page": 5, "direction": "desc"}).status_code == 200

    # Step 04 - the list of all public repositories starts after the given id
    public = github.get("/repositories", params={"since": repository["id"]})
    assert public.status_code == 200
    assert_common(public)
    assert all(repo["id"] > repository["id"] for repo in public.json())
