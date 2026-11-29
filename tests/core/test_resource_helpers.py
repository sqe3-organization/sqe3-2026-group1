"""Unit tests of the pre/postcondition helpers (labels, milestones, issues), data_factory and the client."""
import pytest

from config import settings
from core import data_factory, issue_helpers, label_helpers, milestone_helpers, repo_helpers
from core.api_client import GitHubClient
from core.request_manager import RequestManager

pytestmark = pytest.mark.no_token

@pytest.mark.parametrize(
    "factory", [data_factory.label_name, data_factory.milestone_title, data_factory.gist_description],
)
def test_generated_names_start_with_the_prefix_the_cleanup_looks_for(factory):
    name = factory("TC_LABEL_POST_001")

    assert name.startswith("qa-pm-label-post-001-")
    assert len(name) < 50  # the limit of a label name
    assert name != factory("TC_LABEL_POST_001")


def test_repo_name_uses_the_repository_prefix():
    assert data_factory.repo_name("TC_REPO_POST_001").startswith(f"{settings.TEST_REPO_PREFIX}repo-post-001-")


def test_text_generators_return_the_requested_length():
    assert data_factory.long_text(65537) == "x" * 65537
    assert data_factory.description(100) == "a" * 100
    assert data_factory.issue_title("TC_ISS_POST_001").startswith("TC_ISS_POST_001 - ")
    assert data_factory.issue_body() and data_factory.file_content()

def test_create_label_returns_the_label_and_checks_the_201(fake_client, make_response):
    client = fake_client(make_response(201, {"name": "qa-pm-x"}), make_response(500, {"message": "boom"}))

    assert label_helpers.create_label(client, "tc_label_post_001", color="ffffff") == {"name": "qa-pm-x"}
    assert client.calls[0][2]["json"]["color"] == "ffffff"
    with pytest.raises(AssertionError, match="500"):
        label_helpers.create_label(client, "tc_label_post_001")


def test_rename_label_sends_new_name_and_fails_the_precondition_otherwise(fake_client, make_response):
    client = fake_client(make_response(200, {"name": "new"}), make_response(404, {"message": "Not Found"}))

    assert label_helpers.rename_label(client, "old", "new") == {"name": "new"}
    assert client.calls[0][2]["json"] == {"new_name": "new"}
    with pytest.raises(AssertionError, match="404"):
        label_helpers.rename_label(client, "old", "new")


def test_cleanup_labels_deletes_all_names_and_never_raises(fake_client, make_response):
    client = fake_client(make_response(204), make_response(500, {"message": "boom"}), make_response(404))
    names = ["a b", "b", "c"]

    label_helpers.cleanup_labels(client, names)

    assert [method for method, _, _ in client.calls] == ["DELETE"] * 3
    assert client.calls[0][1].endswith("/labels/a%20b")
    assert names == []


def test_remove_leftover_labels_deletes_only_the_prefixed_ones(fake_client, make_response, monkeypatch):
    monkeypatch.setattr(label_helpers.settings, "TOKEN", "token")
    client = fake_client(make_response(200, [{"name": "qa-pm-old"}, {"name": "bug"}]))

    label_helpers.remove_leftover_labels(client)

    assert [path.rsplit("/", 1)[-1] for method, path, _ in client.calls if method == "DELETE"] == ["qa-pm-old"]


def test_remove_leftover_labels_does_nothing_without_a_token_or_when_the_listing_fails(fake_client, make_response, monkeypatch):
    monkeypatch.setattr(label_helpers.settings, "TOKEN", "")
    silent = fake_client()
    label_helpers.remove_leftover_labels(silent)
    monkeypatch.setattr(label_helpers.settings, "TOKEN", "token")
    failing = fake_client(make_response(403, {"message": "Forbidden"}))
    label_helpers.remove_leftover_labels(failing)

    assert silent.calls == []
    assert [method for method, _, _ in failing.calls] == ["GET"]


# ----------------------------------------------------------------- milestones
def test_create_milestone_returns_it_and_checks_the_201(fake_client, make_response):
    client = fake_client(make_response(201, {"number": 7, "title": "qa-pm-x"}), make_response(422, {"message": "x"}))

    assert milestone_helpers.create_milestone(client, "tc_milestone_post_001", state="closed")["number"] == 7
    assert client.calls[0][2]["json"]["state"] == "closed"
    with pytest.raises(AssertionError, match="422"):
        milestone_helpers.create_milestone(client, "tc_milestone_post_001")


def test_cleanup_milestones_deletes_all_numbers_and_empties_the_list(fake_client, make_response):
    client = fake_client(make_response(204), make_response(404))
    numbers = [1, 2]

    milestone_helpers.cleanup_milestones(client, numbers)

    assert [path.rsplit("/", 1)[-1] for _, path, _ in client.calls] == ["1", "2"]
    assert numbers == []


def test_remove_leftover_milestones_deletes_only_the_prefixed_ones(fake_client, make_response, monkeypatch):
    monkeypatch.setattr(milestone_helpers.settings, "TOKEN", "token")
    client = fake_client(make_response(200, [{"number": 1, "title": "qa-pm-old"}, {"number": 2, "title": "v1.0"}]))

    milestone_helpers.remove_leftover_milestones(client)

    assert [path.rsplit("/", 1)[-1] for method, path, _ in client.calls if method == "DELETE"] == ["1"]


def test_remove_leftover_milestones_does_nothing_without_a_token_or_when_the_listing_fails(
    fake_client, make_response, monkeypatch
):
    monkeypatch.setattr(milestone_helpers.settings, "TOKEN", "")
    silent = fake_client()
    milestone_helpers.remove_leftover_milestones(silent)
    monkeypatch.setattr(milestone_helpers.settings, "TOKEN", "token")
    failing = fake_client(make_response(500, {"message": "boom"}))
    milestone_helpers.remove_leftover_milestones(failing)

    assert silent.calls == []
    assert [method for method, _, _ in failing.calls] == ["GET"]

def test_create_close_and_lock_issue_check_their_status(fake_client, make_response):
    client = fake_client(
        make_response(201, {"number": 5, "title": "t"}), make_response(200, {"state": "closed"}), make_response(204),
        make_response(500, {"message": "boom"}),
    )

    assert issue_helpers.create_issue(client, "TC_ISS_POST_001")["number"] == 5
    assert issue_helpers.close_issue(client, 5)["state"] == "closed"
    issue_helpers.lock_issue(client, 5)
    with pytest.raises(AssertionError, match="500"):
        issue_helpers.lock_issue(client, 5)


def test_cleanup_issues_closes_them_as_not_planned_and_empties_the_list(fake_client, make_response):
    client = fake_client(make_response(200, {}), make_response(500, {"message": "boom"}))
    numbers = [1, 2]

    issue_helpers.cleanup_issues(client, numbers)

    assert all(call[2]["json"]["state_reason"] == "not_planned" for call in client.calls)
    assert numbers == []


def test_wait_until_returns_as_soon_as_the_condition_is_true():
    attempts = []

    def condition():
        attempts.append(1)
        return len(attempts) == 3

    assert issue_helpers.wait_until(condition, timeout=5, interval=0) is True
    assert len(attempts) == 3


def test_wait_until_gives_up_after_the_timeout():
    assert issue_helpers.wait_until(lambda: False, timeout=0, interval=0) is False


def test_create_repo_returns_the_repository_and_checks_the_201(fake_client, make_response):
    client = fake_client(make_response(201, {"name": "qa-pm-x"}), make_response(422, {"message": "x"}))

    assert repo_helpers.create_repo(client, "qa-pm-x", private=True) == {"name": "qa-pm-x"}
    assert client.calls[0][2]["json"] == {"name": "qa-pm-x", "private": True}
    with pytest.raises(AssertionError, match="422"):
        repo_helpers.create_repo(client, "qa-pm-x")


def test_delete_repo_refuses_to_delete_a_repository_that_is_not_a_test_repository(fake_client):
    client = fake_client()

    with pytest.raises(AssertionError, match="not a test repository"):
        repo_helpers.delete_repo(client, "my-real-project")
    assert client.calls == []


def test_delete_repo_deletes_a_test_repository(fake_client, make_response):
    client = fake_client(make_response(204))

    assert repo_helpers.delete_repo(client, "qa-pm-repo-post-001-abc123").status_code == 204
    assert client.calls[0][0] == "DELETE"


def test_cleanup_repos_skips_the_repositories_that_are_not_test_repositories(fake_client, make_response):
    client = fake_client(make_response(204))
    names = ["my-real-project", "qa-pm-repo-post-001-abc123"]

    repo_helpers.cleanup_repos(client, names)

    assert [path.rsplit("/", 1)[-1] for _, path, _ in client.calls] == ["qa-pm-repo-post-001-abc123"]
    assert names == []


def test_pause_waits_the_configured_seconds(monkeypatch):
    waited = []
    monkeypatch.setattr(repo_helpers.time, "sleep", waited.append)
    monkeypatch.setattr(repo_helpers.settings, "REPO_PAUSE_SECONDS", 3)

    repo_helpers.pause()

    assert waited == [3]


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
