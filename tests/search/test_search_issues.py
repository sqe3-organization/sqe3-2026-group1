"""TC_SEARCH_ISS_001 to TC_SEARCH_ISS_003."""


def test_TC_SEARCH_ISS_001_search_by_repo(anonymous_client):
    """Verify issues can be searched by repo."""
    response = anonymous_client.get(
        f"{anonymous_client.base_url}/search/issues",
        params={"q": "repo:octocat/Hello-World"},
    )

    assert response.status_code == 200
    data = response.json()
    assert isinstance(data["total_count"], int)
    assert isinstance(data["items"], list)


def test_TC_SEARCH_ISS_003_non_existent_term(anonymous_client):
    """Unique non-existent term returns empty results."""
    response = anonymous_client.get(
        f"{anonymous_client.base_url}/search/issues",
        params={"q": '"xyz999abc888def777unique_test_never_exist"'},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["total_count"] == 0
    assert isinstance(data["items"], list) and len(data["items"]) == 0