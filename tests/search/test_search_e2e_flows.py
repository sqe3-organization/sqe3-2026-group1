"""E2E flow of the Search API across its endpoints (Lab 6, Activity 1).

Written to raise the API coverage measured by core/api_coverage.py: before it, only
/search/repositories and /search/issues were exercised. The flow goes from a user to their
repository and then searches the labels, commits, code and topics of that repository, the way a
person explores a project. It uses the github client, so every request reaches the log.
The Search API allows 30 requests per minute with a token: the flow sends 8.
"""
import pytest

from config import settings
from config.settings import Endpoints
from core.assertions import assert_schema
from core.schemas import ERROR_SCHEMA

PUBLIC_REPOSITORY = f"{settings.PUBLIC_OWNER}/{settings.PUBLIC_REPO}"


def items_of(response):
    assert response.status_code == 200, response.text
    return response.json()["items"]


@pytest.mark.e2e
def test_tc_search_e2e_003_verify_the_exploration_of_a_project_through_search(github):
    # Step 01 - find the owner as a user
    users = items_of(github.get("/search/users", params={"q": f"user:{settings.PUBLIC_OWNER}", "per_page": 1}))
    assert [user["login"] for user in users] == [settings.PUBLIC_OWNER]

    # Step 02 - find the repository of the owner
    repositories = items_of(github.get(Endpoints.SEARCH_REPOSITORIES, params={
        "q": f"repo:{PUBLIC_REPOSITORY}", "sort": "updated", "order": "desc", "page": 1}))
    assert repositories[0]["full_name"] == PUBLIC_REPOSITORY
    repository_id = repositories[0]["id"]

    # Step 03 - its labels: the search needs the numeric id of the repository
    labels = items_of(github.get("/search/labels", params={
        "repository_id": repository_id, "q": "bug", "sort": "created", "order": "asc", "per_page": 5}))
    assert all("bug" in (label["name"] + (label["description"] or "")).lower() for label in labels)

    # Step 04 - its merge commits, oldest first (commit search needs a text, not only qualifiers)
    commits = items_of(github.get("/search/commits", params={
        "q": f"merge repo:{PUBLIC_REPOSITORY}", "sort": "committer-date", "order": "asc", "per_page": 5}))
    assert commits, "the repository has commits"
    assert all(commit["repository"]["full_name"] == PUBLIC_REPOSITORY for commit in commits)

    # Step 05 - a file of the repository by its name (code search needs a token)
    files = items_of(github.get("/search/code", params={
        "q": f"repo:{PUBLIC_REPOSITORY} filename:README", "per_page": 5}))
    assert any(item["name"].startswith("README") for item in files)

    # Step 06 - the topic of the API, curated or not
    topics = items_of(github.get("/search/topics", params={"q": "rest-api", "per_page": 5}))
    assert any(topic["name"] == "rest-api" for topic in topics)


@pytest.mark.e2e
@pytest.mark.negative
def test_tc_search_e2e_004_verify_that_the_searches_without_their_required_parameters_return_422(github):
    without_query = github.get("/search/users")
    assert without_query.status_code == 422
    assert_schema(without_query.json(), ERROR_SCHEMA)

    without_repository_id = github.get("/search/labels", params={"q": "bug"})
    assert without_repository_id.status_code == 422
    assert_schema(without_repository_id.json(), ERROR_SCHEMA)
