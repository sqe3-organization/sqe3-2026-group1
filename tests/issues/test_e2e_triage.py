"""E2E flows that connect Issues with Labels and Milestones (Lab 6, Activity 1).

They were written to raise the API coverage measured by core/api_coverage.py: the operations that
link an issue to its labels and its milestone, and the list filters, were not exercised by any test.
"""
import pytest

from config import settings
from config.settings import Endpoints
from core import data_factory
from core.assertions import assert_schema
from core.issue_helpers import cleanup_issues, wait_until
from core.label_helpers import cleanup_labels, create_label
from core.milestone_helpers import cleanup_milestones, create_milestone
from core.schemas import ERROR_SCHEMA, ISSUE_SCHEMA, LABEL_SCHEMA


def issue_labels_path(number):
    return f"{Endpoints.issue(number)}/labels"


def label_names(response):
    return {label["name"] for label in response.json()}


def numbers_of(response):
    return {issue["number"] for issue in response.json()}


@pytest.fixture
def triage_resources(github):
    """[Pre and Cleanup] Two labels and one milestone; afterwards the issues are closed and the rest deleted."""
    resources = {
        "labels": [create_label(github, "TC_ISS_E2E_003")["name"], create_label(github, "TC_ISS_E2E_003")["name"]],
        "milestone": create_milestone(github, "TC_ISS_E2E_003")["number"],
        "issues": [],
    }
    yield resources
    cleanup_issues(github, resources["issues"])
    cleanup_labels(github, list(resources["labels"]))
    cleanup_milestones(github, [resources["milestone"]])


@pytest.mark.e2e
def test_tc_iss_e2e_003_verify_the_triage_of_an_issue_with_labels_and_a_milestone(github, triage_resources):
    first_label, second_label = triage_resources["labels"]
    milestone = triage_resources["milestone"]

    # Step 01 - create the issue already assigned, labelled and in the milestone
    created = github.post(Endpoints.ISSUES, json={
        "title": data_factory.issue_title("TC_ISS_E2E_003"),
        "body": data_factory.issue_body(),
        "labels": [first_label],
        "milestone": milestone,
        "assignees": [settings.OWNER],
    })
    assert created.status_code == 201
    assert_schema(created.json(), ISSUE_SCHEMA)
    number = created.json()["number"]
    triage_resources["issues"].append(number)
    assert created.json()["milestone"]["number"] == milestone

    # Step 02 - the labels of the issue
    labels = github.get(issue_labels_path(number), params={"per_page": 10})
    assert labels.status_code == 200
    assert label_names(labels) == {first_label}
    assert_schema(labels.json()[0], LABEL_SCHEMA)

    # Step 03 - add a second label (POST adds, it does not replace)
    added = github.post(issue_labels_path(number), json={"labels": [second_label]})
    assert added.status_code == 200
    assert label_names(added) == {first_label, second_label}

    # Step 04 - the repository list finds it with each filter of the triage
    filters = {"milestone": milestone, "labels": first_label, "creator": settings.OWNER,
               "assignee": settings.OWNER, "state": "open", "sort": "updated", "direction": "desc"}
    assert wait_until(lambda: number in numbers_of(github.get(Endpoints.ISSUES, params=filters))), \
        "the issue was not found with the triage filters"

    # Step 05 - the labels of the milestone come from its issues
    milestone_labels = github.get(f"{Endpoints.milestone(milestone)}/labels")
    assert milestone_labels.status_code == 200
    assert {first_label, second_label} <= label_names(milestone_labels)

    # Step 06 - replace all the labels (PUT)
    replaced = github.put(issue_labels_path(number), json={"labels": [second_label]})
    assert replaced.status_code == 200
    assert label_names(replaced) == {second_label}

    # Step 07 - remove one label, then all of them
    removed = github.delete(f"{issue_labels_path(number)}/{second_label}")
    assert removed.status_code == 200
    assert removed.json() == []
    github.post(issue_labels_path(number), json={"labels": [first_label, second_label]})
    assert github.delete(issue_labels_path(number)).status_code == 204

    # Step 08 - final state: no labels, still in the milestone
    final = github.get(Endpoints.issue(number))
    assert final.status_code == 200
    assert final.json()["labels"] == []
    assert final.json()["milestone"]["number"] == milestone


@pytest.mark.e2e
@pytest.mark.negative
def test_tc_iss_e2e_004_verify_the_label_operations_on_an_issue_that_does_not_exist(github):
    missing = settings.NON_EXISTENT_ISSUE

    listed = github.get(issue_labels_path(missing))
    assert listed.status_code == 404
    assert_schema(listed.json(), ERROR_SCHEMA)
    assert github.post(issue_labels_path(missing), json={"labels": ["bug"]}).status_code == 404
    assert github.delete(f"{issue_labels_path(missing)}/bug").status_code == 404


@pytest.mark.e2e
@pytest.mark.negative
def test_tc_iss_e2e_005_verify_that_adding_labels_that_are_not_a_list_returns_422(github, open_issue):
    response = github.post(issue_labels_path(open_issue["number"]), json={"labels": "not-a-list"})
    assert response.status_code == 422
    assert_schema(response.json(), ERROR_SCHEMA)


@pytest.mark.e2e
def test_tc_iss_e2e_006_verify_that_the_issues_of_the_user_include_a_new_issue(github, open_issue):
    """GET /issues and GET /user/issues list the issues assigned to (or created by) the authenticated user."""
    params = {"filter": "created", "state": "open", "sort": "created", "direction": "desc", "per_page": 50}

    assert wait_until(lambda: open_issue["number"] in {
        issue["number"] for issue in github.get("/user/issues", params=params).json()
        if issue["repository"]["name"] == settings.REPO
    }), "the new issue is not in /user/issues"

    everywhere = github.get("/issues", params={**params, "pulls": "false"})
    assert everywhere.status_code == 200
    assert all("repository" in issue for issue in everywhere.json())


@pytest.mark.e2e
@pytest.mark.negative
def test_tc_iss_e2e_007_verify_that_an_invalid_filter_of_the_issue_list_returns_422(github):
    response = github.get(Endpoints.ISSUES, params={"milestone": "not-a-number"})
    assert response.status_code == 422
    assert_schema(response.json(), ERROR_SCHEMA)
