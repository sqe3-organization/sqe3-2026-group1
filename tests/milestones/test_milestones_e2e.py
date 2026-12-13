"""E2E flows of the Milestones endpoints: several requests chained, each one depending on the previous result."""
import pytest

from config.settings import Endpoints
from core import data_factory
from core.assertions import assert_common, assert_schema
from core.issue_helpers import wait_until
from core.schemas import MILESTONE_SCHEMA

DUE_DATE = "2026-12-31T00:00:00Z"


def _listed_milestone_numbers(github, state):
    response = github.get(Endpoints.MILESTONES, params={"state": state, "per_page": 100})
    return [milestone["number"] for milestone in response.json()]


def _issue_counters_of(github, number):
    milestone = github.get(Endpoints.milestone(number)).json()
    return milestone["open_issues"], milestone["closed_issues"]


@pytest.mark.e2e
def test_tc_milestone_e2e_001_verify_the_full_lifecycle_of_a_milestone(github, milestone_numbers_to_clean_up):
    title = data_factory.milestone_title("tc_milestone_e2e_001")

    # Step 01 - create
    created = github.post(Endpoints.MILESTONES, json={"title": title, "state": "open", "due_on": DUE_DATE})
    assert created.status_code == 201
    assert_common(created)
    assert_schema(created.json(), MILESTONE_SCHEMA)
    number = created.json()["number"]
    milestone_numbers_to_clean_up.append(number)

    # Step 02 - read it by number
    read = github.get(Endpoints.milestone(number))
    assert read.status_code == 200
    assert (read.json()["title"], read.json()["state"]) == (title, "open")

    # Step 03 - it appears in the list of open milestones
    assert wait_until(lambda: number in _listed_milestone_numbers(github, "open")), "milestone not in the open list"

    # Step 04 - update the title
    new_title = f"{title}-updated"
    updated = github.patch(Endpoints.milestone(number), json={"title": new_title})
    assert updated.status_code == 200
    assert updated.json()["title"] == new_title

    # Step 05 - close it: it moves from the open list to the closed list
    closed = github.patch(Endpoints.milestone(number), json={"state": "closed"})
    assert closed.status_code == 200
    assert (closed.json()["state"], isinstance(closed.json()["closed_at"], str)) == ("closed", True)
    assert wait_until(lambda: number in _listed_milestone_numbers(github, "closed")), "milestone not in the closed list"
    assert number not in _listed_milestone_numbers(github, "open")

    # Step 06 - reopen it
    reopened = github.patch(Endpoints.milestone(number), json={"state": "open"})
    assert reopened.status_code == 200
    assert (reopened.json()["state"], reopened.json()["closed_at"]) == ("open", None)

    # Step 07 - delete it
    assert github.delete(Endpoints.milestone(number)).status_code == 204

    # Step 08 - it can no longer be read and it left the lists
    assert github.get(Endpoints.milestone(number)).status_code == 404
    assert wait_until(lambda: number not in _listed_milestone_numbers(github, "all")), "deleted milestone still listed"


@pytest.mark.e2e
def test_tc_milestone_e2e_002_verify_that_the_issue_counters_follow_the_issues_of_the_milestone(
    github, existing_milestone, created_issues
):
    number = existing_milestone["number"]

    # Step 01 - a new milestone has no issues
    assert _issue_counters_of(github, number) == (0, 0)

    # Step 02 - create an issue inside the milestone: one open issue
    issue = github.post(
        Endpoints.ISSUES, json={"title": data_factory.issue_title("TC_MILESTONE_E2E_002"), "milestone": number}
    )
    assert issue.status_code == 201
    issue_number = issue.json()["number"]
    created_issues.append(issue_number)
    assert issue.json()["milestone"]["number"] == number
    assert wait_until(lambda: _issue_counters_of(github, number) == (1, 0)), "the open issue was not counted"

    # Step 03 - close the issue: one closed issue
    closed = github.patch(Endpoints.issue(issue_number), json={"state": "closed", "state_reason": "completed"})
    assert closed.status_code == 200
    assert wait_until(lambda: _issue_counters_of(github, number) == (0, 1)), "the closed issue was not counted"

    # Step 04 - delete the milestone: the issue stays but no longer belongs to any milestone
    assert github.delete(Endpoints.milestone(number)).status_code == 204
    issue_after_delete = github.get(Endpoints.issue(issue_number))
    assert issue_after_delete.status_code == 200
    assert wait_until(lambda: github.get(Endpoints.issue(issue_number)).json()["milestone"] is None), (
        "the issue still belongs to the deleted milestone"
    )
