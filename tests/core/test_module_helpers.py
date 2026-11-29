"""Unit tests of the pre and postconditions of each module (core/*_helpers.py, layer 2).

The log lines of the helpers are covered in test_helpers_logging.py. These tests cover what
the helpers send to the API and how they react to each answer. A fake client records every
call and answers with the status chosen by the test, so nothing reaches GitHub.
"""
from types import SimpleNamespace

import pytest

from config import settings
from config.settings import Endpoints
from core import gist_helpers, issue_helpers, label_helpers, milestone_helpers, repo_helpers

pytestmark = pytest.mark.no_token


class RecordingClient:
    """Records every call and answers with the status and body set for its HTTP method."""

    def __init__(self, answers=None):
        self.answers = answers or {}
        self.calls = []

    def _answer(self, method, path, **kwargs):
        self.calls.append((method, path, kwargs))
        status_code, body = self.answers.get(method, (200, {}))
        return SimpleNamespace(status_code=status_code, json=lambda: body)

    def get(self, path, params=None):
        return self._answer("GET", path, params=params)

    def post(self, path, json=None):
        return self._answer("POST", path, json=json)

    def patch(self, path, json=None):
        return self._answer("PATCH", path, json=json)

    def put(self, path, json=None):
        return self._answer("PUT", path, json=json)

    def delete(self, path):
        return self._answer("DELETE", path)

    def methods_and_paths(self):
        return [(method, path) for method, path, _ in self.calls]


@pytest.fixture
def with_token(monkeypatch):
    """The session cleanups only run when a token is configured."""
    monkeypatch.setattr(settings, "TOKEN", "token-for-unit-tests")


@pytest.fixture
def without_token(monkeypatch):
    monkeypatch.setattr(settings, "TOKEN", "")


# ----------------------------------------------------------------- issues
def test_create_issue_sends_the_title_and_the_extra_fields():
    client = RecordingClient({"POST": (201, {"number": 7, "title": "t"})})

    issue_helpers.create_issue(client, "TC_ISS_POST_001", labels=["bug"])

    method, path, kwargs = client.calls[0]
    assert (method, path) == ("POST", Endpoints.ISSUES)
    assert kwargs["json"]["title"].startswith("TC_ISS_POST_001 - ")
    assert kwargs["json"]["labels"] == ["bug"]


def test_close_issue_sends_the_state_and_the_reason():
    client = RecordingClient({"PATCH": (200, {"state": "closed"})})

    issue_helpers.close_issue(client, 7, reason="not_planned")

    assert client.calls[0] == ("PATCH", Endpoints.issue(7), {"json": {"state": "closed", "state_reason": "not_planned"}})


def test_close_issue_raises_when_the_api_refuses():
    with pytest.raises(AssertionError, match="could not close #7"):
        issue_helpers.close_issue(RecordingClient({"PATCH": (403, {})}), 7)


def test_lock_issue_expects_a_204():
    client = RecordingClient({"PUT": (204, None)})

    issue_helpers.lock_issue(client, 7, reason="spam")

    assert client.calls[0] == ("PUT", Endpoints.issue_lock(7), {"json": {"lock_reason": "spam"}})
    with pytest.raises(AssertionError, match="could not lock #7"):
        issue_helpers.lock_issue(RecordingClient({"PUT": (422, {})}), 7)


def test_cleanup_closes_every_issue_and_empties_the_list():
    client = RecordingClient({"PATCH": (200, {})})
    numbers = [1, 2, 3]

    issue_helpers.cleanup_issues(client, numbers)

    assert [path for _, path, _ in client.calls] == [Endpoints.issue(1), Endpoints.issue(2), Endpoints.issue(3)]
    assert all(kwargs["json"]["state_reason"] == "not_planned" for _, _, kwargs in client.calls)
    assert not numbers


def test_cleanup_keeps_going_after_a_failure():
    client = RecordingClient({"PATCH": (500, {})})

    issue_helpers.cleanup_issues(client, [1, 2])

    assert len(client.calls) == 2


def test_wait_until_returns_as_soon_as_the_condition_is_met(monkeypatch):
    monkeypatch.setattr(issue_helpers.time, "sleep", lambda _seconds: None)
    answers = iter([None, [], ["issue"]])

    assert issue_helpers.wait_until(lambda: next(answers), timeout=10, interval=0) == ["issue"]


def test_wait_until_gives_up_after_the_timeout(monkeypatch):
    clock = iter([0, 0, 5, 11, 20])
    monkeypatch.setattr(issue_helpers.time, "monotonic", lambda: next(clock))
    monkeypatch.setattr(issue_helpers.time, "sleep", lambda _seconds: None)
    attempts = []

    result = issue_helpers.wait_until(lambda: attempts.append(1) or False, timeout=10, interval=1)

    assert result is False
    assert len(attempts) == 3


# ----------------------------------------------------------------- labels
def test_create_label_sends_a_prefixed_name_and_a_default_color():
    client = RecordingClient({"POST": (201, {"name": "qa-pm-x"})})

    label_helpers.create_label(client, "TC_LABEL_POST_001")

    payload = client.calls[0][2]["json"]
    assert payload["name"].startswith("qa-pm-label-post-001-")
    assert payload["color"] == "1D76DB"


def test_create_label_lets_the_test_override_the_payload():
    client = RecordingClient({"POST": (201, {"name": "custom"})})

    label_helpers.create_label(client, "TC_LABEL_POST_001", name="custom", color="FFFFFF")

    assert client.calls[0][2]["json"]["name"] == "custom"
    assert client.calls[0][2]["json"]["color"] == "FFFFFF"


def test_rename_label_sends_the_new_name_and_raises_on_failure():
    client = RecordingClient({"PATCH": (200, {"name": "new"})})

    label_helpers.rename_label(client, "old name", "new")

    assert client.calls[0] == ("PATCH", Endpoints.label("old name"), {"json": {"new_name": "new"}})
    with pytest.raises(AssertionError, match="could not rename 'old'"):
        label_helpers.rename_label(RecordingClient({"PATCH": (404, {})}), "old", "new")


def test_cleanup_labels_deletes_every_label_and_empties_the_list():
    client = RecordingClient({"DELETE": (204, None)})
    names = ["qa-pm-a", "qa-pm-b"]

    label_helpers.cleanup_labels(client, names)

    assert client.methods_and_paths() == [("DELETE", Endpoints.label("qa-pm-a")), ("DELETE", Endpoints.label("qa-pm-b"))]
    assert not names


@pytest.mark.usefixtures("with_token")
def test_leftover_labels_only_deletes_the_ones_with_the_prefix():
    client = RecordingClient({"GET": (200, [{"name": "bug"}, {"name": "qa-pm-old"}, {"name": "good first issue"}])})

    label_helpers.remove_leftover_labels(client)

    assert ("DELETE", Endpoints.label("qa-pm-old")) in client.methods_and_paths()
    assert [method for method, _ in client.methods_and_paths()].count("DELETE") == 1


@pytest.mark.usefixtures("without_token")
def test_leftover_labels_does_nothing_without_a_token():
    client = RecordingClient()

    label_helpers.remove_leftover_labels(client)

    assert not client.calls


@pytest.mark.usefixtures("with_token")
def test_leftover_labels_deletes_nothing_when_the_list_fails():
    client = RecordingClient({"GET": (500, [])})

    label_helpers.remove_leftover_labels(client)

    assert client.methods_and_paths() == [("GET", Endpoints.LABELS)]


# ----------------------------------------------------------------- milestones
def test_create_milestone_sends_an_open_prefixed_milestone():
    client = RecordingClient({"POST": (201, {"number": 3, "title": "qa-pm-x"})})

    milestone_helpers.create_milestone(client, "TC_MS_POST_001")

    payload = client.calls[0][2]["json"]
    assert payload["title"].startswith("qa-pm-ms-post-001-")
    assert payload["state"] == "open"


def test_create_milestone_raises_when_the_api_refuses():
    with pytest.raises(AssertionError, match="could not create the milestone"):
        milestone_helpers.create_milestone(RecordingClient({"POST": (422, {})}), "TC_MS_POST_001")


@pytest.mark.usefixtures("with_token")
def test_leftover_milestones_lists_all_states_and_deletes_only_test_ones():
    client = RecordingClient({"GET": (200, [{"number": 1, "title": "v1.0"}, {"number": 2, "title": "qa-pm-old"}])})

    milestone_helpers.remove_leftover_milestones(client)

    assert client.calls[0][2]["params"]["state"] == "all"
    assert ("DELETE", Endpoints.milestone(2)) in client.methods_and_paths()
    assert ("DELETE", Endpoints.milestone(1)) not in client.methods_and_paths()


def test_cleanup_milestones_deletes_every_number_and_empties_the_list():
    client = RecordingClient({"DELETE": (404, None)})
    numbers = [4, 5]

    milestone_helpers.cleanup_milestones(client, numbers)

    assert client.methods_and_paths() == [("DELETE", Endpoints.milestone(4)), ("DELETE", Endpoints.milestone(5))]
    assert not numbers


# ----------------------------------------------------------------- gists
def test_create_gist_has_two_files_by_default_and_is_secret():
    client = RecordingClient({"POST": (201, {"id": "abc"})})

    gist_helpers.create_gist(client, "TC_GIST_POST_001")

    payload = client.calls[0][2]["json"]
    assert set(payload["files"]) == {gist_helpers.MAIN_FILE, gist_helpers.SECOND_FILE}
    assert payload["public"] is False
    assert payload["description"].startswith("qa-pm-gist-post-001-")


def test_create_gist_accepts_an_empty_files_dictionary():
    client = RecordingClient({"POST": (201, {"id": "abc"})})

    gist_helpers.create_gist(client, "TC_GIST_POST_001", files={})

    assert client.calls[0][2]["json"]["files"] == {}


def test_build_files_creates_one_entry_with_content_per_name():
    files = gist_helpers.build_files("a.py", "b.txt")

    assert set(files) == {"a.py", "b.txt"}
    assert all(file["content"] for file in files.values())


def test_create_gist_raises_when_the_api_refuses():
    with pytest.raises(AssertionError, match="Could not create the test Gist: 422"):
        gist_helpers.create_gist(RecordingClient({"POST": (422, {})}), "TC_GIST_POST_001")


def test_get_and_cleanup_gists_use_the_gist_endpoint():
    client = RecordingClient({"DELETE": (204, None)})
    gist_ids = ["a1", "b2"]

    gist_helpers.get_gist(client, "a1")
    gist_helpers.cleanup_gists(client, gist_ids)

    assert client.methods_and_paths() == [
        ("GET", Endpoints.gist("a1")),
        ("DELETE", Endpoints.gist("a1")),
        ("DELETE", Endpoints.gist("b2")),
    ]
    assert not gist_ids


@pytest.mark.usefixtures("without_token")
def test_leftover_gists_and_milestones_do_nothing_without_a_token():
    client = RecordingClient()

    gist_helpers.remove_leftover_gists(client)
    milestone_helpers.remove_leftover_milestones(client)

    assert not client.calls


@pytest.mark.usefixtures("with_token")
def test_leftover_gists_and_milestones_delete_nothing_when_the_list_fails():
    client = RecordingClient({"GET": (500, [])})

    gist_helpers.remove_leftover_gists(client)
    milestone_helpers.remove_leftover_milestones(client)

    assert [method for method, _ in client.methods_and_paths()] == ["GET", "GET"]


@pytest.mark.usefixtures("with_token")
def test_leftover_gists_ignores_gists_without_description():
    client = RecordingClient({"GET": (200, [{"id": "1", "description": None}, {"id": "2", "description": "qa-pm-x"}])})

    gist_helpers.remove_leftover_gists(client)

    assert client.methods_and_paths()[1:] == [("DELETE", Endpoints.gist("2"))]


# ----------------------------------------------------------------- repositories
def test_create_repo_posts_the_name_and_the_extra_fields():
    client = RecordingClient({"POST": (201, {"name": "qa-pm-x"})})

    repo_helpers.create_repo(client, "qa-pm-x", private=True)

    assert client.calls[0] == ("POST", Endpoints.USER_REPOS, {"json": {"name": "qa-pm-x", "private": True}})
    with pytest.raises(AssertionError, match="could not create 'qa-pm-x'"):
        repo_helpers.create_repo(RecordingClient({"POST": (422, {})}), "qa-pm-x")


@pytest.mark.parametrize("name", ["sqe3-issues-test", "my-project"])
def test_delete_repo_refuses_a_repository_that_is_not_a_test_one(name):
    client = RecordingClient()

    with pytest.raises(AssertionError, match="Refusing to delete"):
        repo_helpers.delete_repo(client, name)

    assert not client.calls


def test_delete_repo_refuses_the_read_only_repository_even_with_the_prefix(monkeypatch):
    monkeypatch.setattr(settings, "READ_REPO", "qa-pm-read-only")
    client = RecordingClient()

    with pytest.raises(AssertionError, match="Refusing to delete"):
        repo_helpers.delete_repo(client, "qa-pm-read-only")

    assert not client.calls


def test_cleanup_repos_skips_the_names_that_are_not_test_repositories():
    client = RecordingClient({"DELETE": (204, None)})
    names = ["qa-pm-a", "production-repo", "qa-pm-b"]

    repo_helpers.cleanup_repos(client, names)

    assert client.methods_and_paths() == [
        ("DELETE", Endpoints.repository("qa-pm-a")),
        ("DELETE", Endpoints.repository("qa-pm-b")),
    ]
    assert not names


def test_pause_waits_the_seconds_of_the_settings(monkeypatch):
    waited = []
    monkeypatch.setattr(settings, "REPO_PAUSE_SECONDS", 0.5)
    monkeypatch.setattr(repo_helpers.time, "sleep", waited.append)

    repo_helpers.pause()

    assert waited == [0.5]
