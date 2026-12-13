"""Load profiles, thresholds and the reader of the Locust results used by the performance tests."""
import csv
import math
from dataclasses import dataclass
from pathlib import Path

from config import settings

MIN_SECONDS_BETWEEN_REQUESTS = 0.5
MAX_SECONDS_BETWEEN_REQUESTS = 1.5
FASTEST_REQUESTS_PER_USER_PER_SECOND = 1 / MIN_SECONDS_BETWEEN_REQUESTS

DEFAULT_PROFILE_NAME = "smoke"
TOTAL_ROW_NAME = "Aggregated"
PERCENTILE_95_COLUMN = "95%"


@dataclass(frozen=True)
class LoadStage:
    ends_at_seconds: int
    target_users: int
    users_started_per_second: int


@dataclass(frozen=True)
class LoadProfile:
    name: str
    stages: tuple

    @property
    def duration_seconds(self):
        return self.stages[-1].ends_at_seconds

    @property
    def most_requests_it_can_send(self):
        user_seconds = 0
        previous_stage_end = 0
        for stage in self.stages:
            stage_length = stage.ends_at_seconds - previous_stage_end
            user_seconds += stage.target_users * stage_length
            previous_stage_end = stage.ends_at_seconds
        return math.ceil(user_seconds * FASTEST_REQUESTS_PER_USER_PER_SECOND)


PROFILES = {
    profile.name: profile
    for profile in (
        LoadProfile("smoke", (LoadStage(15, 1, 1),)),
        LoadProfile("normal", (LoadStage(10, 1, 1), LoadStage(40, 3, 1))),
        LoadProfile("ramp", (LoadStage(10, 1, 1), LoadStage(25, 3, 1), LoadStage(40, 5, 1), LoadStage(55, 8, 1))),
        LoadProfile("spike", (LoadStage(15, 2, 1), LoadStage(25, 10, 5), LoadStage(40, 2, 5))),
    )
}


def get_profile(profile_name):
    if profile_name not in PROFILES:
        raise ValueError(f"Unknown load profile '{profile_name}'. Valid profiles: {', '.join(PROFILES)}")
    return PROFILES[profile_name]


def find_stage_running_at(profile, seconds_since_start):
    for stage in profile.stages:
        if seconds_since_start < stage.ends_at_seconds:
            return stage
    return None


@dataclass(frozen=True)
class LoadResult:
    total_requests: int
    failed_requests: int
    average_response_ms: float
    p95_response_ms: float
    requests_per_second: float

    @property
    def failure_ratio(self):
        return self.failed_requests / self.total_requests if self.total_requests else 1.0


@dataclass(frozen=True)
class Thresholds:
    max_failure_ratio: float
    max_p95_response_ms: int


def thresholds_from_settings():
    return Thresholds(
        max_failure_ratio=settings.PERFORMANCE_MAX_FAILURE_RATIO,
        max_p95_response_ms=settings.PERFORMANCE_MAX_P95_RESPONSE_TIME_MS,
    )


def read_total_result(locust_stats_csv_path):
    with Path(locust_stats_csv_path).open(newline="", encoding="utf-8") as stats_file:
        for row in csv.DictReader(stats_file):
            if row["Name"] == TOTAL_ROW_NAME:
                return LoadResult(
                    total_requests=int(row["Request Count"]),
                    failed_requests=int(row["Failure Count"]),
                    average_response_ms=float(row["Average Response Time"]),
                    p95_response_ms=float(row[PERCENTILE_95_COLUMN]),
                    requests_per_second=float(row["Requests/s"]),
                )
    raise ValueError(f"No '{TOTAL_ROW_NAME}' row in {locust_stats_csv_path}: Locust did not send any request")


def find_threshold_violations(result, thresholds):
    violations = []
    if result.total_requests == 0:
        violations.append("Locust did not send any request")
    if result.failure_ratio > thresholds.max_failure_ratio:
        violations.append(
            f"failure ratio {result.failure_ratio:.1%} ({result.failed_requests} of {result.total_requests} requests)"
            f" is above the limit of {thresholds.max_failure_ratio:.1%}"
        )
    if result.p95_response_ms > thresholds.max_p95_response_ms:
        violations.append(
            f"95th percentile {result.p95_response_ms:.0f} ms is above the limit of {thresholds.max_p95_response_ms} ms"
        )
    return violations
