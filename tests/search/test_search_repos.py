"""TC_SEARCH_GET_001 to TC_SEARCH_GET_010 (representative subset)."""


def test_TC_SEARCH_GET_001_search_by_language(search_client):
    """Verify repos can be searched by language."""
    response = search_client.get(
        f"{search_client.base_url}/search/repositories",
        params={"q": "language:python", "per_page": 5},
    )

    assert response.status_code == 200
    assert response.elapsed.total_seconds() * 1000 < 5000

    data = response.json()
    assert isinstance(data["total_count"], int) and data["total_count"] > 0
    assert isinstance(data["incomplete_results"], bool)
    assert isinstance(data["items"], list) and len(data["items"]) > 0
    assert data["items"][0]["language"].lower() == "python"
    assert "x-ratelimit-limit" in response.headers


def test_TC_SEARCH_GET_006_per_page_capped_at_100(search_client):
    """Empirical finding: API caps per_page at 100 instead of returning 422."""
    response = search_client.get(
        f"{search_client.base_url}/search/repositories",
        params={"q": "test", "per_page": 101},
    )

    assert response.status_code == 200
    data = response.json()
    assert isinstance(data["items"], list)
    assert len(data["items"]) <= 100
    assert response.headers.get("x-ratelimit-limit") == "30"


def test_TC_SEARCH_GET_009_no_token(anonymous_client):
    """Public search works without token, rate limit is 10/min."""
    response = anonymous_client.get(
        f"{anonymous_client.base_url}/search/repositories",
        params={"q": "language:javascript", "per_page": 5},
    )

    assert response.status_code == 200
    assert response.headers.get("x-ratelimit-limit") == "10"
    assert isinstance(response.json()["items"], list)
