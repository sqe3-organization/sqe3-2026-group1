"""E2E flows of the Labels endpoints: several requests chained, each one depending on the previous result."""
import pytest

from config.settings import Endpoints
from core import data_factory
from core.assertions import assert_common, assert_schema
from core.issue_helpers import wait_until
from core.label_assertions import assert_label_does_not_exist, assert_label_matches
from core.schemas import LABEL_SCHEMA

LABEL_COLOR = "1D76DB"
UPDATED_COLOR = "E99695"


def _listed_label_names(github):
    return [label["name"] for label in github.get(Endpoints.LABELS, params={"per_page": 100}).json()]


@pytest.mark.e2e
def test_tc_label_e2e_001_verify_the_full_lifecycle_of_a_label(github, label_names_to_clean_up):
    name = data_factory.label_name("tc_label_e2e_001")
    label_names_to_clean_up.append(name)

    # Step 01 - create
    created = github.post(Endpoints.LABELS, json={"name": name, "color": LABEL_COLOR, "description": "Created"})
    assert created.status_code == 201
    assert_common(created)
    assert_schema(created.json(), LABEL_SCHEMA)

    # Step 02 - read it by name
    read = github.get(Endpoints.label(name))
    assert read.status_code == 200
    assert_label_matches(read.json(), created.json())

    # Step 03 - it appears in the list of the repository
    assert wait_until(lambda: name in _listed_label_names(github)), "label not found in the list"

    # Step 04 - update the color and the description
    updated_values = {"color": UPDATED_COLOR, "description": "Updated"}
    updated = github.patch(Endpoints.label(name), json=updated_values)
    assert updated.status_code == 200
    assert_label_matches(updated.json(), {**created.json(), **updated_values})

    # Step 05 - rename it
    renamed_name = data_factory.label_name("tc_label_e2e_001")
    label_names_to_clean_up.append(renamed_name)
    renamed = github.patch(Endpoints.label(name), json={"new_name": renamed_name})
    assert renamed.status_code == 200
    assert renamed.json()["name"] == renamed_name

    # Step 06 - the old name is gone and the new one keeps the updated values
    assert_label_does_not_exist(github, name)
    read_after_rename = github.get(Endpoints.label(renamed_name))
    assert read_after_rename.status_code == 200
    assert_label_matches(read_after_rename.json(), {**updated.json(), "name": renamed_name})

    # Step 07 - delete it
    assert github.delete(Endpoints.label(renamed_name)).status_code == 204

    # Step 08 - it can no longer be read and it left the list
    assert_label_does_not_exist(github, renamed_name)
    assert wait_until(lambda: renamed_name not in _listed_label_names(github)), "deleted label still in the list"


@pytest.mark.e2e
def test_tc_label_e2e_002_verify_that_deleting_a_label_removes_it_from_the_issues_that_had_it(
    github, existing_label, created_issues
):
    label_name = existing_label["name"]

    # Step 01 - create an issue that already has the label
    issue = github.post(
        Endpoints.ISSUES, json={"title": data_factory.issue_title("TC_LABEL_E2E_002"), "labels": [label_name]}
    )
    assert issue.status_code == 201
    issue_number = issue.json()["number"]
    created_issues.append(issue_number)

    # Step 02 - the issue shows the label
    assert [label["name"] for label in issue.json()["labels"]] == [label_name]

    # Step 03 - delete the label
    assert github.delete(Endpoints.label(label_name)).status_code == 204

    # Step 04 - the issue still exists but no longer has the label
    def labels_of_the_issue():
        return [label["name"] for label in github.get(Endpoints.issue(issue_number)).json()["labels"]]

    assert wait_until(lambda: label_name not in labels_of_the_issue()), "the issue still has the deleted label"
    assert github.get(Endpoints.issue(issue_number)).status_code == 200
