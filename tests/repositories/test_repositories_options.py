"""Optional parameter and boundary coverage tests for the Repositories endpoints.

These tests consolidate optional creation/update settings and listing query parameters into a small
number of API calls so Repositories parameter coverage grows without straining GitHub's secondary
rate limit on POST /user/repos.
"""
import pytest

from config.settings import Endpoints
from core import data_factory
from core.assertions import assert_common, assert_schema
from core.schemas import REPO_SCHEMA


def test_tc_repo_post_010_verify_that_creating_a_repo_with_optional_settings_applies_them(
    github, repo_names_to_clean_up
):
    repo_name = data_factory.repo_name("TC_REPO_POST_010")
    payload = {
        "name": repo_name,
        "description": "Repository created with optional settings",
        "homepage": "https://example.com/sqe3-post-options",
        "private": False,
        "has_issues": False,
        "has_projects": False,
        "has_wiki": False,
        "has_discussions": False,
        "auto_init": True,
        "allow_squash_merge": True,
        "allow_merge_commit": False,
        "allow_rebase_merge": False,
        "delete_branch_on_merge": True,
        "is_template": True,
    }
    response = github.post(Endpoints.USER_REPOS, json=payload)

    assert response.status_code == 201
    repo_names_to_clean_up.append(repo_name)
    assert_common(response)

    body = response.json()
    assert body["name"] == repo_name
    assert body["description"] == payload["description"]
    assert body["homepage"] == payload["homepage"]
    assert body["private"] is False
    assert body["has_issues"] is False
    assert body["has_projects"] is False
    assert body["has_wiki"] is False
    assert body["has_discussions"] is False
    assert body["allow_squash_merge"] is True
    assert body["allow_merge_commit"] is False
    assert body["allow_rebase_merge"] is False
    assert body["delete_branch_on_merge"] is True
    assert body["is_template"] is True
    assert_schema(body, REPO_SCHEMA)


def test_tc_repo_patch_008_verify_that_patching_optional_repository_settings_updates_them(
    github, patch_repo
):
    payload = {
        "description": "Updated optional repository settings",
        "homepage": "https://example.com/sqe3-patch-options",
        "has_issues": False,
        "has_projects": False,
        "has_wiki": False,
        "is_template": True,
        "allow_squash_merge": False,
        "allow_merge_commit": True,
        "allow_rebase_merge": False,
        "delete_branch_on_merge": True,
    }
    response = github.patch(Endpoints.repository(patch_repo["name"]), json=payload)

    assert response.status_code == 200
    assert_common(response)

    body = response.json()
    assert body["description"] == payload["description"]
    assert body["homepage"] == payload["homepage"]
    assert body["has_issues"] is False
    assert body["has_projects"] is False
    assert body["has_wiki"] is False
    assert body["is_template"] is True
    assert body["allow_squash_merge"] is False
    assert body["allow_merge_commit"] is True
    assert body["allow_rebase_merge"] is False
    assert body["delete_branch_on_merge"] is True
    assert_schema(body, REPO_SCHEMA)


@pytest.mark.boundary
def test_tc_repo_get_008_verify_that_listing_user_repos_supports_filtering_sorting_and_pagination_boundaries(
    github,
):
    filtered = github.get(
        Endpoints.USER_REPOS,
        params={
            "visibility": "all",
            "affiliation": "owner",
            "sort": "updated",
            "direction": "desc",
            "per_page": 1,
            "page": 1,
        },
    )
    assert filtered.status_code == 200
    assert_common(filtered)
    filtered_body = filtered.json()
    assert isinstance(filtered_body, list)
    assert len(filtered_body) <= 1

    # GitHub rejects combining `type` with `visibility` or `affiliation` in the same request.
    by_type = github.get(
        Endpoints.USER_REPOS,
        params={"type": "owner", "per_page": 1, "page": 1},
    )
    assert by_type.status_code == 200
    assert_common(by_type)
    by_type_body = by_type.json()
    assert isinstance(by_type_body, list)
    assert len(by_type_body) <= 1
