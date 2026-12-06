"""Search-specific assertion helpers.

Mirrors core/label_assertions.py and core/assertions.py
but focused on the GitHub Search API response contract.
"""

from core.assertions import assert_common, assert_schema

# Search response schema (matches Postman collection)
SEARCH_SCHEMA = {
    "type": "object",
    "required": ["total_count", "incomplete_results", "items"],
    "properties": {
        "total_count": {"type": "integer", "minimum": 0},
        "incomplete_results": {"type": "boolean"},
        "items": {"type": "array"},
    },
}

ERROR_SCHEMA = {
    "type": "object",
    "required": ["message", "documentation_url"],
    "properties": {
        "message": {"type": "string"},
        "documentation_url": {"type": "string"},
    },
}


def assert_search_response(response):
    """Validate a Search API response: status, common headers, schema."""
    assert response.status_code == 200
    assert_common(response)
    assert_schema(response.json(), SEARCH_SCHEMA)


def assert_search_rate_limit(response, expected):
    """Validate the X-RateLimit-Limit header matches the expected value."""
    actual = response.headers.get("x-ratelimit-limit")
    assert actual == str(expected), (
        f"Expected rate limit {expected}, got {actual}"
    )


def assert_no_overlap(page_a_ids, page_b_ids):
    """E2E pagination: two pages must not share any repository IDs."""
    overlap = set(page_a_ids) & set(page_b_ids)
    assert len(overlap) == 0, f"Pagination overlap detected: {overlap}"
