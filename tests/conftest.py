"""Fixtures = the hooks of pytest.

Code before `yield` is the setup (precondition), code after `yield` is the teardown (postcondition).
The scope decides how often it runs: "function" (every test), "module" (once per file),
"session" (once per run). This replaces Postman's pre-request scripts and the Teardown folder.
"""
from pathlib import Path

import pytest

from config import settings
from core import openapi_spec
from core.api_client import GitHubClient
from core.classification import decide_markers_to_add, requires_token
from core.issue_helpers import cleanup_issues, close_issue, create_issue, lock_issue
from core.log_report import generate_report, save_report
from core.logger import get_current_log_file, get_file_only_logger
from core.request_manager import RequestManager
from core.run_logging import LOG_LEVEL_BY_OUTCOME, build_result_message, summarize_test_result
from core.xdist_worker import is_running_in_xdist_worker

logger = get_file_only_logger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
reports_by_test = {}  # test id -> {phase: pytest report}, until the teardown phase finishes
_generated_report_path = None  # set by pytest_sessionfinish; read by pytest_terminal_summary
_is_xdist_controller = False  # True only in the xdist controller process (pytest -n ...)


def pytest_configure(config):
    """Detect whether this process is the pytest-xdist controller.

    Under pytest-xdist, each worker executes tests and emits START/RESULT log lines with its
    worker id (gw0, gw1, ...), while the controller only dispatches work and re-emits reports
    received from workers. Skipping START/RESULT logging in the controller prevents duplicate
    entries and double-counted totals in the generated Markdown report.
    """
    global _is_xdist_controller
    numprocesses = getattr(config.option, "numprocesses", None)
    _is_xdist_controller = bool(numprocesses) and not is_running_in_xdist_worker()


def classify_collected_tests(items):
    """Adds the area, type, priority and stage markers described in core/classification.py."""
    for item in items:
        written_marker_names = {marker.name for marker in item.iter_markers()}
        for marker_name in decide_markers_to_add(written_marker_names, item.path):
            item.add_marker(marker_name)


def pytest_collection_modifyitems(config, items):
    """pytest hook: classify every test and skip the API tests that need a token when GITHUB_TOKEN is empty."""
    classify_collected_tests(items)
    if settings.TOKEN:
        return
    skip = pytest.mark.skip(reason="GITHUB_TOKEN is empty in .env")
    for item in items:
        written_marker_names = {marker.name for marker in item.iter_markers()}
        if requires_token(written_marker_names, item.path):
            item.add_marker(skip)


# ----------------------------------------------------------------- logging hooks
def is_fixture_of_this_project(fixturedef):
    """Fixtures of pytest and of its plugins (tmp_path, capsys, faker...) are not logged."""
    fixture_file = Path(fixturedef.func.__code__.co_filename).resolve()
    return PROJECT_ROOT in fixture_file.parents


def pytest_sessionstart():
    """pytest hook: first line of the log of the run."""
    logger.info("Test run started | log_level=%s | log_file=%s", settings.LOG_LEVEL, get_current_log_file())


def pytest_sessionfinish(exitstatus):
    """pytest hook: last line of the log of the run. Generates the Markdown report automatically.

    Only the xdist controller (or the main process when xdist is not used) generates the report.
    Workers are identified by the PYTEST_XDIST_WORKER environment variable.
    If report generation fails the error is logged and the exit status is never changed.
    """
    global _generated_report_path
    logger.info("Test run finished | exit_status=%s", int(exitstatus))
    if is_running_in_xdist_worker():
        return  # workers do not generate the report
    log_file = get_current_log_file()
    if log_file is None or not log_file.is_file():
        return
    try:
        report_text = generate_report(log_file)
        _generated_report_path = save_report(report_text, log_file)
    except Exception as exc:  # noqa: BLE001
        logger.error("Report generation failed: %s", exc)


def pytest_terminal_summary(terminalreporter):
    """pytest hook: tells where the log and the report of the run were written."""
    terminalreporter.write_line(f"Log file of this run: {get_current_log_file()}")
    if _generated_report_path is not None:
        terminalreporter.write_line(f"Report saved in: {_generated_report_path}")


@pytest.hookimpl(wrapper=True)
def pytest_fixture_setup(fixturedef):
    """pytest hook: logs the setup (precondition) of every fixture of this project."""
    if is_fixture_of_this_project(fixturedef):
        logger.debug("Fixture setup: %s (scope=%s)", fixturedef.argname, fixturedef.scope)
    return (yield)


def pytest_fixture_post_finalizer(fixturedef):
    """pytest hook: logs the cleanup (postcondition) of every fixture of this project."""
    if is_fixture_of_this_project(fixturedef):
        logger.debug("Fixture cleanup: %s (scope=%s)", fixturedef.argname, fixturedef.scope)


def pytest_runtest_logstart(nodeid):
    """pytest hook: a test is about to start."""
    if _is_xdist_controller:
        return  # already logged by the worker that executes the test
    logger.info("START %s", nodeid)


def pytest_runtest_logreport(report):
    """pytest hook: collects the reports of the three phases and logs the result of the test
    once its teardown has finished."""
    if _is_xdist_controller:
        return  # already logged by the worker; prevents double-counting in the report
    reports_by_phase = reports_by_test.setdefault(report.nodeid, {})
    reports_by_phase[report.when] = report
    if report.when != "teardown":
        return
    result = summarize_test_result(reports_by_test.pop(report.nodeid))
    markers = set(report.keywords)
    logger.log(LOG_LEVEL_BY_OUTCOME[result.outcome], "%s", build_result_message(report.nodeid, result, markers))


# ----------------------------------------------------------------- request manager (Singleton)
@pytest.fixture(scope="session", autouse=True)
def request_manager():
    """[Pre and Cleanup] The only RequestManager of the run: every client below shares its session.
    Its connections are closed once, after the last test."""
    manager = RequestManager.get_instance()
    yield manager
    RequestManager.reset()


# ----------------------------------------------------------------- clients (session scope)
# Each client is one identity (token); all of them send through the same RequestManager.
@pytest.fixture(scope="session")
def github():
    return GitHubClient()


@pytest.fixture(scope="session")
def anonymous():
    return GitHubClient(token=None)


@pytest.fixture(scope="session")
def invalid_client():
    return GitHubClient(token=settings.INVALID_TOKEN)


# ----------------------------------------------------------------- cleanup only
@pytest.fixture
def created_issues(github):
    """[Cleanup] The test appends the numbers it creates; they are closed afterwards,
    even when the test fails."""
    numbers = []
    yield numbers
    cleanup_issues(github, numbers)


# ----------------------------------------------------------------- pre + cleanup
@pytest.fixture
def open_issue(github, request):
    """[Pre and Cleanup] A fresh open issue for each test."""
    tc_id = request.node.name.split("_verify")[0].replace("test_", "").upper()
    issue = create_issue(github, tc_id)
    yield issue
    cleanup_issues(github, [issue["number"]])


@pytest.fixture
def closed_issue(github, open_issue):
    """[Pre] Builds on open_issue (fixtures can depend on other fixtures)."""
    return close_issue(github, open_issue["number"])


@pytest.fixture
def locked_issue(github, open_issue):
    lock_issue(github, open_issue["number"])
    return open_issue


@pytest.fixture(scope="session")
def openapi_spec_description():
    """The official OpenAPI description of GitHub (downloaded once to .cache/). A test that uses it is
    skipped, with the reason, when it is neither cached nor downloadable."""
    try:
        return openapi_spec.load_spec()
    except openapi_spec.SpecNotAvailable as error:
        pytest.skip(str(error))
