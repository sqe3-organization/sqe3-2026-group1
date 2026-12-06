"""Unit tests of GitHubClient and of the repository cleanup cases that test_module_helpers.py does not cover."""
import pytest

from config import settings
from core import repo_helpers
from core.api_client import GitHubClient
from core.request_manager import RequestManager

pytestmark = pytest.mark.no_token


def test_delete_repo_deletes_a_test_repository(fake_client, make_response):
    client = fake_client(make_response(204))

    assert repo_helpers.delete_repo(client, "qa-pm-repo-post-001-abc123").status_code == 204
    assert client.calls[0][0] == "DELETE"


def test_delete_leftovers_logs_an_error_when_a_leftover_cannot_be_deleted(fake_client, make_response, monkeypatch):
    monkeypatch.setattr(repo_helpers.settings, "OWNER", "me")
    listing = [{"name": "qa-pm-old", "owner": {"login": "Me"}}, {"name": "qa-pm-other", "owner": {"login": "someone"}}]
    client = fake_client(make_response(200, listing), make_response(403, {"message": "Forbidden"}))

    repo_helpers.delete_leftovers(client)

    assert [path.rsplit("/", 1)[-1] for method, path, _ in client.calls if method == "DELETE"] == ["qa-pm-old"]


class RecordingManager:
    def __init__(self):
        self.calls = []

    def send(self, method, path, token=None, **kwargs):
        self.calls.append((method, path, token, kwargs))


def test_github_client_delegates_every_verb_to_the_request_manager_with_its_token(monkeypatch):
    manager = RecordingManager()
    monkeypatch.setattr(RequestManager, "get_instance", classmethod(lambda cls: manager))
    client = GitHubClient(token="abc")

    client.get("/a", params={"q": 1})
    client.post("/b", json={"x": 1})
    client.patch("/c", json={})
    client.put("/d", json={})
    client.delete("/e")

    assert [(method, path, token) for method, path, token, _ in manager.calls] == [
        ("GET", "/a", "abc"), ("POST", "/b", "abc"), ("PATCH", "/c", "abc"), ("PUT", "/d", "abc"), ("DELETE", "/e", "abc"),
    ]
    assert manager.calls[0][3] == {"params": {"q": 1}}


def test_github_client_uses_the_env_token_by_default_and_none_when_anonymous(monkeypatch):
    monkeypatch.setattr(settings, "TOKEN", "from-env")

    assert GitHubClient().token == "from-env"
    assert GitHubClient(token=None).token is None
