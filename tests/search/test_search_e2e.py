"""TC_SEARCH_E2E_001 and TC_SEARCH_E2E_002."""


def test_TC_SEARCH_E2E_001_search_and_detail(search_client, search_context):
    """Search returns a repo, then GET /repos/{full_name} matches it."""
    # Step 1: Search
    response = search_client.get(
        f"{search_client.base_url}/search/repositories",
        params={"q": "language:python", "per_page": 1},
    )
    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) > 0

    search_context["repo_full_name"] = items[0]["full_name"]
    search_context["repo_language"] = items[0]["language"]

    # Step 2: Detail
    detail = search_client.get(
        f"{search_client.base_url}/repos/{search_context['repo_full_name']}"
    )
    assert detail.status_code == 200
    assert detail.json()["full_name"] == search_context["repo_full_name"]
    assert detail.json()["language"] == search_context["repo_language"]


def test_TC_SEARCH_E2E_002_pagination_consistency(search_client):
    """Page 1 and Page 2 must not share any repository IDs."""
    page1 = search_client.get(
        f"{search_client.base_url}/search/repositories",
        params={"q": "test", "page": 1, "per_page": 5},
    )
    page2 = search_client.get(
        f"{search_client.base_url}/search/repositories",
        params={"q": "test", "page": 2, "per_page": 5},
    )

    assert page1.status_code == 200
    assert page2.status_code == 200

    ids1 = [item["id"] for item in page1.json()["items"]]
    ids2 = [item["id"] for item in page2.json()["items"]]

    overlap = set(ids1) & set(ids2)
    assert len(overlap) == 0, f"Pagination overlap: {overlap}"
