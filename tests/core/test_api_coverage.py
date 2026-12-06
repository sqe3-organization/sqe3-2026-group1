"""Unit tests of the API coverage metric (core/api_coverage.py). They do not call GitHub."""
import pytest

from core import api_coverage
from core.api_catalog import CATALOG, MODULES, Operation
from core.api_coverage import ObservedRequest, OperationMatcher, measure_coverage, parse_request_line

ISSUES_PATH = "/repos/{owner}/{repo}/issues"
SMALL_CATALOG = [
    Operation("issues", "GET", ISSUES_PATH, (200, 404), ("state", "per_page")),
    Operation("issues", "POST", ISSUES_PATH, (201, 422), ("title", "body")),
    Operation("gists", "GET", "/gists/public", (200,), ()),
    Operation("gists", "GET", "/gists/{gist_id}", (200, 404), ()),
]

LOG_LINE = ("2026-12-06 10:00:00,000 | host | main | DEBUG   | POST /repos/me/repo/issues -> 201 in 350 ms"
            " | auth=token | params=None | request_body={'title': 'a | b', 'body': 'x'} | response_body={}\n")


def test_parse_request_line_reads_method_path_status_and_parameters():
    message = LOG_LINE.split(" | ", 4)[4]
    request = parse_request_line(message)
    assert request == ObservedRequest("POST", "/repos/me/repo/issues", 201, frozenset({"title", "body"}))


def test_parse_request_line_reads_query_parameters_from_params_and_from_the_url():
    request = parse_request_line(
        "GET /search/issues?sort=created -> 200 in 10 ms | auth=anonymous | params={'q': 'bug'} "
        "| request_body=None | response_body=[]")
    assert request.path == "/search/issues"
    assert request.parameter_names == {"q", "sort"}


def test_parse_request_line_accepts_the_short_format_without_details():
    assert parse_request_line("DELETE /gists/abc -> 204 in 5 ms") == ObservedRequest("DELETE", "/gists/abc", 204)


@pytest.mark.parametrize("message", ["START tests/x.py::test_y", "RESULT PASSED | 3 ms | tests/x.py::test_y"])
def test_parse_request_line_ignores_lines_that_are_not_requests(message):
    assert parse_request_line(message) is None


def test_top_level_keys_finds_keys_of_a_body_that_the_log_cut():
    cut_body = "{'description': 'gist', 'files': {'a.txt': {'content': 'aaaa... (900 characters)"
    assert {"description", "files"} <= api_coverage.top_level_keys(cut_body)


def test_matcher_prefers_the_literal_template_over_a_path_parameter():
    matcher = OperationMatcher(SMALL_CATALOG)
    assert matcher.find("GET", "/gists/public").path == "/gists/public"
    assert matcher.find("GET", "/gists/0a1b2c").path == "/gists/{gist_id}"


def test_matcher_returns_none_for_an_endpoint_outside_the_catalog():
    assert OperationMatcher(SMALL_CATALOG).find("GET", "/user") is None
    assert OperationMatcher(SMALL_CATALOG).find("DELETE", "/repos/me/repo/issues") is None


def test_measure_coverage_counts_each_criterion():
    requests = [
        ObservedRequest("GET", "/repos/me/repo/issues", 200, frozenset({"state"})),
        ObservedRequest("POST", "/repos/me/repo/issues", 422, frozenset({"body"})),
        ObservedRequest("GET", "/gists/public", 200),
    ]
    result = measure_coverage(requests, SMALL_CATALOG)

    assert result.counts("path") == (2, 3)
    assert result.counts("operation") == (3, 4)
    assert result.counts("parameter") == (2, 4)
    assert result.counts("status class") == (3, 7)   # GET 2XX, POST 4XX, /gists/public 2XX
    assert result.counts("status code") == (3, 7)
    assert result.by_module["gists"].counts("operation") == (1, 2)


def test_measure_coverage_keeps_undocumented_codes_and_unknown_endpoints_out_of_the_metric():
    requests = [
        ObservedRequest("POST", "/repos/me/repo/issues", 401),
        ObservedRequest("GET", "/user", 200),
    ]
    result = measure_coverage(requests, SMALL_CATALOG)

    assert result.counts("status code") == (0, 7)
    assert result.undocumented_statuses == {f"POST {ISSUES_PATH}": {401}}
    assert result.requests_out_of_catalog == {"GET /user": 1}


def test_main_writes_the_report_of_a_log(tmp_path):
    log_file = tmp_path / "test_run_1.log"
    log_file.write_text(LOG_LINE, encoding="utf-8")
    output = tmp_path / "coverage.md"

    assert api_coverage.main([str(log_file), "--output", str(output)]) == 0
    report = output.read_text(encoding="utf-8")
    assert "# API coverage report" in report
    assert "`POST /repos/{owner}/{repo}/issues`" in report


def test_main_fails_when_the_log_has_no_request_lines(tmp_path):
    log_file = tmp_path / "test_run_2.log"
    log_file.write_text("2026-12-06 10:00:00,000 | host | main | INFO    | Test run started\n", encoding="utf-8")
    assert api_coverage.main([str(log_file), "--output", str(tmp_path / "x.md")]) == 1


def test_catalog_has_unique_operations_of_known_modules():
    keys = [operation.key for operation in CATALOG]
    assert len(keys) == len(set(keys))
    assert {operation.module for operation in CATALOG} == set(MODULES)
