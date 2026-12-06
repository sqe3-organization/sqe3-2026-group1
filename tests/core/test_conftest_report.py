"""Unit tests for the automatic report generation in tests/conftest.py.

They test the pytest_sessionfinish and pytest_terminal_summary hooks in isolation,
using monkeypatching so no log file or GitHub call is needed.
"""
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, call, patch

import pytest

pytestmark = pytest.mark.no_token


# ---------------------------------------------------------------------------
# Helpers to call the hook functions directly without running a full pytest session
# ---------------------------------------------------------------------------

def _import_conftest():
    """Return the top-level conftest module (already imported by pytest)."""
    import tests.conftest as conftest  # noqa: PLC0415
    return conftest


# ---------------------------------------------------------------------------
# pytest_sessionfinish — Change 2 behaviour
# ---------------------------------------------------------------------------

def test_pytest_sessionfinish_generates_report_when_not_xdist_worker(tmp_path, monkeypatch):
    """When PYTEST_XDIST_WORKER is not set the hook calls generate_report and save_report."""
    conftest = _import_conftest()
    fake_log = tmp_path / "test_run_20261129_000000.log"
    fake_log.write_text("", encoding="utf-8")

    monkeypatch.delenv("PYTEST_XDIST_WORKER", raising=False)
    monkeypatch.setattr("tests.conftest._generated_report_path", None, raising=False)

    with patch("tests.conftest.get_current_log_file", return_value=fake_log), \
         patch("tests.conftest.generate_report", return_value="# report") as mock_gen, \
         patch("tests.conftest.save_report", return_value=Path("reports/fake_report.md")) as mock_save:
        conftest.pytest_sessionfinish(exitstatus=0)

    mock_gen.assert_called_once_with(fake_log)
    mock_save.assert_called_once_with("# report", fake_log)


def test_pytest_sessionfinish_skips_report_for_xdist_workers(tmp_path, monkeypatch):
    """When PYTEST_XDIST_WORKER is set the hook returns early without generating a report."""
    conftest = _import_conftest()
    fake_log = tmp_path / "test_run_20261129_000000.log"
    fake_log.write_text("", encoding="utf-8")

    monkeypatch.setenv("PYTEST_XDIST_WORKER", "gw0")

    with patch("tests.conftest.get_current_log_file", return_value=fake_log), \
         patch("tests.conftest.generate_report") as mock_gen, \
         patch("tests.conftest.save_report") as mock_save:
        conftest.pytest_sessionfinish(exitstatus=0)

    mock_gen.assert_not_called()
    mock_save.assert_not_called()


def test_pytest_sessionfinish_does_not_raise_if_report_generation_fails(tmp_path, monkeypatch):
    """If generate_report raises an exception the hook must not propagate it."""
    conftest = _import_conftest()
    fake_log = tmp_path / "test_run_20261129_000000.log"
    fake_log.write_text("", encoding="utf-8")

    monkeypatch.delenv("PYTEST_XDIST_WORKER", raising=False)

    with patch("tests.conftest.get_current_log_file", return_value=fake_log), \
         patch("tests.conftest.generate_report", side_effect=RuntimeError("disk full")):
        # Must not raise — the hook swallows all exceptions
        conftest.pytest_sessionfinish(exitstatus=0)


def test_pytest_sessionfinish_skips_report_when_log_file_is_none(monkeypatch):
    """If get_current_log_file returns None the hook returns early without generating a report."""
    conftest = _import_conftest()

    monkeypatch.delenv("PYTEST_XDIST_WORKER", raising=False)

    with patch("tests.conftest.get_current_log_file", return_value=None), \
         patch("tests.conftest.save_report") as mock_save:
        conftest.pytest_sessionfinish(exitstatus=0)

    mock_save.assert_not_called()


def test_pytest_sessionfinish_stores_the_report_path(tmp_path, monkeypatch):
    """The hook stores the saved path in _generated_report_path for pytest_terminal_summary."""
    import tests.conftest as conftest  # noqa: PLC0415

    fake_log = tmp_path / "test_run_20261129_000000.log"
    fake_log.write_text("", encoding="utf-8")
    expected_path = Path("reports/test_run_20261129_000000_report.md")

    monkeypatch.delenv("PYTEST_XDIST_WORKER", raising=False)

    with patch("tests.conftest.get_current_log_file", return_value=fake_log), \
         patch("tests.conftest.generate_report", return_value="# report"), \
         patch("tests.conftest.save_report", return_value=expected_path):
        conftest.pytest_sessionfinish(exitstatus=0)

    assert conftest._generated_report_path == expected_path


# ---------------------------------------------------------------------------
# pytest_terminal_summary — prints path only when report was generated
# ---------------------------------------------------------------------------

def test_pytest_terminal_summary_prints_report_path_when_it_was_generated(monkeypatch):
    """When _generated_report_path is set the hook writes the path to the terminal."""
    import tests.conftest as conftest  # noqa: PLC0415

    fake_path = Path("reports/fake_report.md")
    monkeypatch.setattr(conftest, "_generated_report_path", fake_path)

    terminal = MagicMock()
    with patch("tests.conftest.get_current_log_file", return_value=Path("logs/fake.log")):
        conftest.pytest_terminal_summary(terminal)

    written_lines = [c.args[0] for c in terminal.write_line.call_args_list]
    assert any("reports/fake_report.md" in line for line in written_lines)


def test_pytest_terminal_summary_does_not_print_report_path_when_none(monkeypatch):
    """When _generated_report_path is None the hook does not write a report line."""
    import tests.conftest as conftest  # noqa: PLC0415

    monkeypatch.setattr(conftest, "_generated_report_path", None)

    terminal = MagicMock()
    with patch("tests.conftest.get_current_log_file", return_value=Path("logs/fake.log")):
        conftest.pytest_terminal_summary(terminal)

    written_lines = [c.args[0] for c in terminal.write_line.call_args_list]
    assert not any("Report saved" in line for line in written_lines)


# ---------------------------------------------------------------------------
# pytest_configure & xdist deduplication of START / RESULT log lines
# ---------------------------------------------------------------------------

def test_pytest_configure_detects_xdist_controller(monkeypatch):
    """When numprocesses is set and PYTEST_XDIST_WORKER is absent, process is the controller."""
    conftest = _import_conftest()
    monkeypatch.delenv("PYTEST_XDIST_WORKER", raising=False)
    monkeypatch.setattr(conftest, "_is_xdist_controller", False)

    fake_config = SimpleNamespace(option=SimpleNamespace(numprocesses=4))
    conftest.pytest_configure(fake_config)

    assert conftest._is_xdist_controller is True


def test_pytest_configure_is_false_for_xdist_worker_and_sequential_run(monkeypatch):
    """Workers (PYTEST_XDIST_WORKER set) and sequential runs (numprocesses=None) are not controller."""
    conftest = _import_conftest()
    monkeypatch.setattr(conftest, "_is_xdist_controller", True)

    # Worker process
    monkeypatch.setenv("PYTEST_XDIST_WORKER", "gw0")
    conftest.pytest_configure(SimpleNamespace(option=SimpleNamespace(numprocesses=4)))
    assert conftest._is_xdist_controller is False

    # Sequential process
    monkeypatch.delenv("PYTEST_XDIST_WORKER", raising=False)
    conftest.pytest_configure(SimpleNamespace(option=SimpleNamespace(numprocesses=None)))
    assert conftest._is_xdist_controller is False


def test_xdist_controller_skips_duplicate_start_and_result_logs(monkeypatch):
    """Under pytest-xdist, the controller skips START and RESULT so tests are not double-counted."""
    conftest = _import_conftest()
    monkeypatch.setattr(conftest, "_is_xdist_controller", True)

    fake_report = SimpleNamespace(
        nodeid="tests/core/test_dummy.py::test_example",
        when="teardown",
        keywords={},
    )
    with patch.object(conftest.logger, "info") as mock_info, \
         patch.object(conftest.logger, "log") as mock_log:
        conftest.pytest_runtest_logstart(fake_report.nodeid)
        conftest.pytest_runtest_logreport(fake_report)

    mock_info.assert_not_called()
    mock_log.assert_not_called()


def test_worker_or_sequential_logs_start_and_result(monkeypatch):
    """When not the xdist controller, START and RESULT are logged normally."""
    conftest = _import_conftest()
    monkeypatch.setattr(conftest, "_is_xdist_controller", False)
    monkeypatch.setattr(conftest, "reports_by_test", {})

    nodeid = "tests/core/test_dummy.py::test_example"
    reports = [
        SimpleNamespace(nodeid=nodeid, when="setup", outcome="passed", passed=True, failed=False, skipped=False, duration=0.01, longrepr=None, keywords={"smoke": 1}),
        SimpleNamespace(nodeid=nodeid, when="call", outcome="passed", passed=True, failed=False, skipped=False, duration=0.02, longrepr=None, keywords={"smoke": 1}),
        SimpleNamespace(nodeid=nodeid, when="teardown", outcome="passed", passed=True, failed=False, skipped=False, duration=0.01, longrepr=None, keywords={"smoke": 1}),
    ]
    with patch.object(conftest.logger, "info") as mock_info, \
         patch.object(conftest.logger, "log") as mock_log:
        conftest.pytest_runtest_logstart(nodeid)
        for rep in reports:
            conftest.pytest_runtest_logreport(rep)

    mock_info.assert_called_once_with("START %s", nodeid)
    mock_log.assert_called_once()

