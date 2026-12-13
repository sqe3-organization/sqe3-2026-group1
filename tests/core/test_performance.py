import pytest

from core.performance import (
    FASTEST_REQUESTS_PER_USER_PER_SECOND,
    PROFILES,
    LoadProfile,
    LoadResult,
    LoadStage,
    Thresholds,
    find_stage_running_at,
    find_threshold_violations,
    get_profile,
    read_total_result,
)

pytestmark = pytest.mark.no_token

LOCUST_STATS_HEADER = (
    '"Type","Name","Request Count","Failure Count","Median Response Time","Average Response Time",'
    '"Min Response Time","Max Response Time","Average Content Size","Requests/s","Failures/s",'
    '"50%","66%","75%","80%","90%","95%","98%","99%","99.9%","99.99%","100%"'
)
SECONDS_PER_MINUTE = 60
GITHUB_LIMIT_POINTS_PER_MINUTE_ON_ONE_ENDPOINT = 900
TWO_OF_THE_FOUR_TASKS_READ_THE_LABELS_ENDPOINT = 2 / 4
TWO_STAGE_PROFILE = LoadProfile("example", (LoadStage(10, 1, 1), LoadStage(40, 3, 2)))
USER_SECONDS_OF_TWO_STAGE_PROFILE = 1 * 10 + 3 * 30
STRICT_THRESHOLDS = Thresholds(max_failure_ratio=0.0, max_p95_response_ms=2000)


def build_result(total_requests=100, failed_requests=0, p95_response_ms=400):
    return LoadResult(
        total_requests=total_requests,
        failed_requests=failed_requests,
        average_response_ms=330,
        p95_response_ms=p95_response_ms,
        requests_per_second=5,
    )


@pytest.mark.parametrize(
    ("run_time_seconds", "expected_users"),
    [(0, 1), (9.9, 1), (10, 3), (39.9, 3)],
)
def test_the_stage_of_a_moment_is_the_first_one_that_has_not_ended(run_time_seconds, expected_users):
    assert find_stage_running_at(TWO_STAGE_PROFILE, run_time_seconds).target_users == expected_users


def test_a_finished_profile_has_no_stage():
    assert find_stage_running_at(TWO_STAGE_PROFILE, 40) is None


def test_the_duration_is_the_end_of_the_last_stage():
    assert TWO_STAGE_PROFILE.duration_seconds == 40


def test_the_most_requests_it_can_send_use_the_fastest_pace_of_every_user():
    expected_requests = USER_SECONDS_OF_TWO_STAGE_PROFILE * FASTEST_REQUESTS_PER_USER_PER_SECOND
    assert TWO_STAGE_PROFILE.most_requests_it_can_send == expected_requests


@pytest.mark.parametrize("profile_name", sorted(PROFILES))
def test_every_profile_stays_below_the_github_limit_of_900_points_per_minute_on_one_endpoint(profile_name):
    profile = get_profile(profile_name)
    highest_user_count = max(stage.target_users for stage in profile.stages)
    requests_per_minute = highest_user_count * FASTEST_REQUESTS_PER_USER_PER_SECOND * SECONDS_PER_MINUTE
    requests_per_minute_on_labels_endpoint = requests_per_minute * TWO_OF_THE_FOUR_TASKS_READ_THE_LABELS_ENDPOINT
    assert requests_per_minute_on_labels_endpoint < GITHUB_LIMIT_POINTS_PER_MINUTE_ON_ONE_ENDPOINT


def test_an_unknown_profile_is_an_error():
    with pytest.raises(ValueError, match="Unknown load profile 'huge'"):
        get_profile("huge")


def test_the_aggregated_row_of_the_statistics_file_is_read(tmp_path):
    stats_file = tmp_path / "locust_stats.csv"
    stats_file.write_text(
        f"{LOCUST_STATS_HEADER}\n"
        'GET,"LOAD_01 list labels (100)",50,1,330,335.5,280,900,2000,0.8,0.02,330,340,350,360,380,400,500,900,900,900\n'
        ',Aggregated,104,2,325,330.25,278,950,1500,1.57,0.03,325,335,345,355,370,390,480,950,950,950\n',
        encoding="utf-8",
    )

    result = read_total_result(stats_file)

    assert result == LoadResult(
        total_requests=104,
        failed_requests=2,
        average_response_ms=330.25,
        p95_response_ms=390,
        requests_per_second=1.57,
    )


def test_a_statistics_file_without_the_aggregated_row_is_an_error(tmp_path):
    stats_file = tmp_path / "locust_stats.csv"
    stats_file.write_text(f"{LOCUST_STATS_HEADER}\n", encoding="utf-8")

    with pytest.raises(ValueError, match="did not send any request"):
        read_total_result(stats_file)


def test_a_result_inside_the_thresholds_has_no_violations():
    assert find_threshold_violations(build_result(), STRICT_THRESHOLDS) == []


def test_a_failed_request_breaks_a_threshold_of_zero_failures():
    violations = find_threshold_violations(build_result(failed_requests=3), STRICT_THRESHOLDS)

    assert len(violations) == 1
    assert "3 of 100 requests" in violations[0]


def test_a_slow_95th_percentile_is_a_violation():
    violations = find_threshold_violations(build_result(p95_response_ms=2500), STRICT_THRESHOLDS)

    assert violations == ["95th percentile 2500 ms is above the limit of 2000 ms"]


def test_a_run_without_requests_is_a_violation():
    violations = find_threshold_violations(build_result(total_requests=0), STRICT_THRESHOLDS)

    assert "Locust did not send any request" in violations
