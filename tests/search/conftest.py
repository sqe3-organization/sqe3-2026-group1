"""Fixtures (hooks) for the Search module.

Equivalent to Postman's collection Pre-request Script (headers)
and pm.environment.set() (state sharing between E2E steps).
"""

import os

import pytest
import requests
from dotenv import load_dotenv

load_dotenv()

BASE_URL = os.environ.get("BASE_URL", "https://api.github.com")
TOKEN = os.environ.get("GITHUB_TOKEN", "")


@pytest.fixture(scope="session")
def search_client():
    """Session-scoped client with GitHub Search headers."""
    session = requests.Session()
    session.headers.update({
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2026-03-10",
        "Authorization": f"Bearer {TOKEN}",
    })
    session.base_url = BASE_URL
    yield session
    session.close()


@pytest.fixture(scope="session")
def anonymous_client():
    """Client without token for public Search tests (rate limit 10/min)."""
    session = requests.Session()
    session.headers.update({
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2026-03-10",
    })
    session.base_url = BASE_URL
    return session


@pytest.fixture(scope="module")
def search_context():
    """Module-scoped dict for E2E chaining (replaces pm.environment.set)."""
    ctx = {}
    yield ctx
    ctx.clear()


def pytest_collection_modifyitems(config, items):
    """Skip authenticated tests when GITHUB_TOKEN is empty."""
    if not TOKEN:
        skip = pytest.mark.skip(reason="GITHUB_TOKEN not set")
        for item in items:
            if "no_token" not in item.keywords:
                item.add_marker(skip)
"""Fixtures of the Search tests (tests/search/conftest.py).

The Search API is read-only: no resource is created or deleted by these tests.
All fixtures are session-scoped because a single client is enough for all tests.
"""
import pytest

from config import settings


# The github, anonymous and invalid_client fixtures come from the global conftest.
# No additional fixtures are needed: Search is a read-only API.
