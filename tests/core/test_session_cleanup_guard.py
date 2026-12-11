"""Unit tests of the xdist guard of the session cleanups of every area (Labels, Milestones, Gists, Repositories).

Each pytest-xdist worker has its own session, so a sweep of the qa-pm- resources made by one worker
would delete the resources that the other workers are using. No request reaches GitHub.
"""
from unittest.mock import patch

import pytest

import tests.gists.conftest as gists_conftest
import tests.labels.conftest as labels_conftest
import tests.milestones.conftest as milestones_conftest
import tests.repositories.conftest as repositories_conftest
from config import settings
from core import gist_helpers
from core.xdist_worker import XDIST_WORKER_ENVIRONMENT_VARIABLE, is_running_in_xdist_worker

pytestmark = pytest.mark.no_token

CLEANUPS = [
    pytest.param(
        labels_conftest,
        "remove_leftover_labels",
        labels_conftest.remove_leftover_test_labels_before_and_after_session,
        id="labels",
    ),
    pytest.param(
        milestones_conftest,
        "remove_leftover_milestones",
        milestones_conftest.remove_leftover_test_milestones_before_and_after_session,
        id="milestones",
    ),
    pytest.param(
        gist_helpers,
        "remove_leftover_gists",
        gists_conftest.remove_leftover_test_gists_before_and_after_session,
        id="gists",
    ),
    pytest.param(
        repositories_conftest,
        "delete_leftovers",
        repositories_conftest.leftovers_cleanup,
        id="repositories",
    ),
]


def run_session_fixture_until_its_teardown_finishes(session_fixture):
    fixture_body = session_fixture.__wrapped__(object())
    next(fixture_body)
    with pytest.raises(StopIteration):
        next(fixture_body)


def test_a_process_with_the_xdist_variable_is_a_worker(monkeypatch):
    monkeypatch.setenv(XDIST_WORKER_ENVIRONMENT_VARIABLE, "gw0")

    assert is_running_in_xdist_worker()


def test_a_process_without_the_xdist_variable_is_not_a_worker(monkeypatch):
    monkeypatch.delenv(XDIST_WORKER_ENVIRONMENT_VARIABLE, raising=False)

    assert not is_running_in_xdist_worker()


@pytest.mark.parametrize("conftest_module, sweep_name, session_fixture", CLEANUPS)
def test_the_sweep_is_skipped_inside_an_xdist_worker(monkeypatch, conftest_module, sweep_name, session_fixture):
    monkeypatch.setenv(XDIST_WORKER_ENVIRONMENT_VARIABLE, "gw0")

    with patch.object(conftest_module, sweep_name) as sweep:
        run_session_fixture_until_its_teardown_finishes(session_fixture)

    sweep.assert_not_called()


@pytest.mark.parametrize("conftest_module, sweep_name, session_fixture", CLEANUPS)
def test_the_sweep_runs_before_and_after_the_session_in_a_sequential_run(
    monkeypatch, conftest_module, sweep_name, session_fixture
):
    monkeypatch.delenv(XDIST_WORKER_ENVIRONMENT_VARIABLE, raising=False)
    monkeypatch.setattr(settings, "TOKEN", "fake-token")

    with patch.object(conftest_module, sweep_name) as sweep:
        fixture_body = session_fixture.__wrapped__(object())
        next(fixture_body)
        assert sweep.call_count == 1
        with pytest.raises(StopIteration):
            next(fixture_body)

    assert sweep.call_count == 2
