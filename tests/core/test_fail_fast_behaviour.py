"""Evidence of the fail-fast and soft assertion behaviour described in docs/fail-fast-and-soft-assertions.md.

Each test runs pytest in a child process over a small suite written in a temporary folder (two failing tests
among five), so the numbers that the document reports are measured again on every run of the unit tests and
they need no token and no network. The captured output of the same commands is in
docs/samples/fail-fast-run.md.
"""

import re
import subprocess
import sys
import textwrap

import pytest

pytestmark = pytest.mark.no_token

PLAIN_SUITE = textwrap.dedent(
    """
    def test_1_passes():
        pass

    def test_2_fails():
        assert 1 == 2

    def test_3_passes():
        pass

    def test_4_fails():
        assert 1 == 2

    def test_5_passes():
        pass
    """
)

SOFT_SUITE = textwrap.dedent(
    """
    from pytest_check import check

    def test_1_soft_failures():
        check.equal(1, 2, "first difference")
        check.equal(3, 4, "second difference")
        check.equal(5, 6, "third difference")

    def test_2_passes():
        pass
    """
)


def run_pytest(tmp_path, suite, *options):
    """Runs pytest in a child process over `suite`. Returns (counts of the summary line, the summary line, the complete output)."""
    (tmp_path / "test_suite.py").write_text(suite, encoding="utf-8")
    (tmp_path / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")  # the project configuration does not apply
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "-q", *options],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    output = result.stdout + result.stderr
    summary = next(line for line in reversed(output.splitlines()) if re.search(r" in [\d.]+s", line))
    counts = {name: int(number) for number, name in re.findall(r"(\d+) (failed|passed|skipped)", summary)}
    return counts, summary, output


def test_without_options_every_test_runs_and_both_failures_are_reported(tmp_path):
    counts, summary, output = run_pytest(tmp_path, PLAIN_SUITE)

    assert counts == {"failed": 2, "passed": 3}
    assert "stopping after" not in output


def test_x_stops_the_run_at_the_first_failed_test(tmp_path):
    counts, summary, output = run_pytest(tmp_path, PLAIN_SUITE, "-x")

    assert counts == {"failed": 1, "passed": 1}
    assert "stopping after 1 failures" in output


def test_maxfail_stops_the_run_after_that_number_of_failed_tests(tmp_path):
    counts, summary, output = run_pytest(tmp_path, PLAIN_SUITE, "--maxfail=2")

    assert counts == {"failed": 2, "passed": 2}
    assert "stopping after 2 failures" in output


def test_the_tests_that_were_not_run_are_not_reported_as_skipped(tmp_path):
    _, summary, output = run_pytest(tmp_path, PLAIN_SUITE, "-x")

    assert "skipped" not in summary


def test_a_test_with_soft_checks_reports_all_the_differences_and_counts_as_one_failed_test(tmp_path):
    counts, summary, output = run_pytest(tmp_path, SOFT_SUITE)

    assert counts == {"failed": 1, "passed": 1}
    assert "Failed Checks: 3" in output
    for difference in ("first difference", "second difference", "third difference"):
        assert difference in output


def test_x_stops_the_run_after_a_test_with_soft_failures(tmp_path):
    counts, summary, output = run_pytest(tmp_path, SOFT_SUITE, "-x")

    assert counts == {"failed": 1}
    assert "stopping after 1 failures" in output
