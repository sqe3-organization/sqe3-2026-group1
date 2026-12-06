"""TC_AUTH_001 and TC_AUTH_002: rate limit differentiation."""


def test_TC_AUTH_001_authenticated_rate_limit(search_client):
    """Authenticated user gets 5000 req/hr on Search API."""
    response = search_client.get(f"{search_client.base_url}/user")

    assert response.status_code == 200
    assert response.headers.get("x-ratelimit-limit") == "5000"
    assert response.elapsed.total_seconds() * 1000 < 5000

    data = response.json()
    assert isinstance(data["login"], str) and len(data["login"]) > 0


def test_TC_AUTH_002_public_search_rate_limit(anonymous_client):
    """Unauthenticated Search is limited to 10 req/min."""
    response = anonymous_client.get(
        f"{anonymous_client.base_url}/search/repositories",
        params={"q": "language:python", "per_page": 5},
    )

    assert response.status_code == 200
    assert response.headers.get("x-ratelimit-limit") == "10"
