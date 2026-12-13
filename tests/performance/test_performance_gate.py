"""Runs Locust with a load profile and checks that its results respect the thresholds."""
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest

from core import performance
from core.logger import get_logger

logger = get_logger(__name__)

pytestmark = [pytest.mark.performance, pytest.mark.requires_token]

PROJECT_ROOT = Path(__file__).resolve().parents[2]
LOCUSTFILE = PROJECT_ROOT / "performance" / "locustfile.py"
RESULTS_DIRECTORY = PROJECT_ROOT / "reports" / "performance"
RATE_LIMIT_PATH = "/rate_limit"
REQUIRED_QUOTA_AS_MULTIPLE_OF_MOST_REQUESTS = 2
EXTRA_SECONDS_FOR_LOCUST_TO_EXIT = 60
EXIT_SUCCESSFULLY_EVEN_WHEN_REQUESTS_FAIL = ["--exit-code-on-error", "0"]


def count_remaining_requests_in_the_hour(github):
    response = github.get(RATE_LIMIT_PATH)
    assert response.status_code == 200, f"GET {RATE_LIMIT_PATH} answered {response.status_code}"
    return response.json()["resources"]["core"]["remaining"]


def skip_when_quota_cannot_cover(github, profile):
    required_quota = profile.most_requests_it_can_send * REQUIRED_QUOTA_AS_MULTIPLE_OF_MOST_REQUESTS
    remaining_quota = count_remaining_requests_in_the_hour(github)
    if remaining_quota < required_quota:
        pytest.skip(
            f"GitHub quota too low: {remaining_quota} requests left, the {profile.name} profile can send up to "
            f"{profile.most_requests_it_can_send} and needs {required_quota} available"
        )


def create_results_directory(profile):
    results_directory = RESULTS_DIRECTORY / f"{profile.name}_{datetime.now():%Y%m%d_%H%M%S}"
    results_directory.mkdir(parents=True)
    return results_directory


def run_locust_headless(profile, results_directory):
    command = [
        sys.executable, "-m", "locust",
        "-f", str(LOCUSTFILE),
        "--headless",
        "--only-summary",
        "--csv", str(results_directory / "locust"),
        "--html", str(results_directory / "report.html"),
        *EXIT_SUCCESSFULLY_EVEN_WHEN_REQUESTS_FAIL,
    ]
    environment = {**os.environ, "PYTHONPATH": str(PROJECT_ROOT), "PERFORMANCE_PROFILE": profile.name}
    finished_process = subprocess.run(
        command,
        cwd=PROJECT_ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=profile.duration_seconds + EXTRA_SECONDS_FOR_LOCUST_TO_EXIT,
    )
    assert finished_process.returncode == 0, f"Locust could not run the profile:\n{finished_process.stderr[-2000:]}"


def log_result(profile, result, results_directory):
    logger.info(
        "Performance profile %s | %d requests | %.2f req/s | average %.0f ms | p95 %.0f ms | %d failed | files in %s",
        profile.name,
        result.total_requests,
        result.requests_per_second,
        result.average_response_ms,
        result.p95_response_ms,
        result.failed_requests,
        results_directory,
    )


def assert_profile_respects_thresholds(github, profile_name):
    profile = performance.get_profile(profile_name)
    skip_when_quota_cannot_cover(github, profile)
    results_directory = create_results_directory(profile)

    run_locust_headless(profile, results_directory)

    result = performance.read_total_result(results_directory / "locust_stats.csv")
    log_result(profile, result, results_directory)
    violations = performance.find_threshold_violations(result, performance.thresholds_from_settings())
    assert not violations, f"The {profile_name} profile broke its thresholds: " + "; ".join(violations)


def test_tc_perf_001_verify_that_the_smoke_profile_stays_within_the_thresholds(github):
    assert_profile_respects_thresholds(github, "smoke")


def test_tc_perf_002_verify_that_the_normal_profile_stays_within_the_thresholds(github):
    assert_profile_respects_thresholds(github, "normal")
