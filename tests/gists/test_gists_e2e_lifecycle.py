"""E2E flows of the CRUD of a Gist: several requests chained, each one depending on the previous result.

TC_GIST_E2E_001 to 004 (star, history, forks, Gists of a user) are in test_gists_e2e.py. These ones follow
the life of the Gist itself and what each operation leaves behind for the next one.
"""

import pytest

from core import data_factory, gist_helpers
from core.assertions import assert_common, assert_schema
from core.gist_assertions import assert_gist_matches_patch_payload, assert_gist_matches_post_payload
from core.issue_helpers import wait_until
from core.schemas import ERROR_SCHEMA, GIST_SCHEMA

RENAMED_FILE = "renamed.py"
ADDED_FILE = "added.txt"


def listed_ids(github):
    """Ids of the first 100 gists of the user (the newest first, so a Gist just created is among them)."""
    return {gist["id"] for gist in gist_helpers.list_gists(github, params={"per_page": 100}).json()}


@pytest.mark.e2e
def test_tc_gist_e2e_005_verify_the_full_lifecycle_of_a_gist(github, gist_ids_to_clean_up):
    payload = gist_helpers.build_payload()  # two files: hello.py and keep.txt

    # Step 01 - create it
    created = gist_helpers.post_gist(github, payload)
    assert created.status_code == 201
    gist_id = created.json()["id"]
    gist_ids_to_clean_up.append(gist_id)
    assert_common(created)
    assert_schema(created.json(), GIST_SCHEMA)
    assert_gist_matches_post_payload(created.json(), payload)

    # Step 02 - read it by id: what was created is what is stored
    read = gist_helpers.get_gist(github, gist_id)
    assert read.status_code == 200
    assert_gist_matches_post_payload(read.json(), payload)

    # Step 03 - it appears in the list of the user
    assert wait_until(lambda: gist_id in listed_ids(github)), "the new gist is not in the list"

    # Step 04 - update the description and the content of one file
    description_and_content = {
        "description": data_factory.gist_description("tc_gist_e2e_005"),
        "files": {gist_helpers.MAIN_FILE: {"content": data_factory.file_content()}},
    }
    updated = gist_helpers.patch_gist(github, gist_id, description_and_content)
    assert updated.status_code == 200
    assert_gist_matches_patch_payload(updated.json(), description_and_content, set(payload["files"]))

    # Step 05 - rename that file: the content survives the new name and the old name is gone
    rename = {"files": {gist_helpers.MAIN_FILE: {"filename": RENAMED_FILE}}}
    renamed = gist_helpers.patch_gist(github, gist_id, rename)
    assert renamed.status_code == 200
    assert_gist_matches_patch_payload(renamed.json(), rename, set(updated.json()["files"]))
    assert (
        renamed.json()["files"][RENAMED_FILE]["content"] == updated.json()["files"][gist_helpers.MAIN_FILE]["content"]
    )

    # Step 06 - add a file and remove another one in the same request
    add_and_remove = {"files": {ADDED_FILE: {"content": data_factory.file_content()}, gist_helpers.SECOND_FILE: None}}
    changed = gist_helpers.patch_gist(github, gist_id, add_and_remove)
    assert changed.status_code == 200
    assert set(changed.json()["files"]) == {RENAMED_FILE, ADDED_FILE}

    # Step 07 - reading it again shows the final state: one description, two files, the first content
    final = gist_helpers.get_gist(github, gist_id).json()
    assert final["description"] == description_and_content["description"]
    assert set(final["files"]) == {RENAMED_FILE, ADDED_FILE}
    assert final["files"][ADDED_FILE]["content"] == add_and_remove["files"][ADDED_FILE]["content"]

    # Step 08 - delete it
    assert gist_helpers.delete_gist(github, gist_id).status_code == 204

    # Step 09 - it can no longer be read and it left the list
    assert gist_helpers.get_gist(github, gist_id).status_code == 404
    assert wait_until(lambda: gist_id not in listed_ids(github)), "the deleted gist is still in the list"


@pytest.mark.e2e
@pytest.mark.negative
def test_tc_gist_e2e_006_verify_that_a_deleted_gist_cannot_be_read_updated_or_deleted_again(github, deleted_gist):
    gist_id = deleted_gist["id"]

    # Step 01 - reading it returns the error of a missing resource, with the schema of an error
    read = gist_helpers.get_gist(github, gist_id)
    assert read.status_code == 404
    assert_schema(read.json(), ERROR_SCHEMA)

    # Step 02 - updating it fails in the same way
    update = gist_helpers.patch_gist(github, gist_id, {"description": "Too late"})
    assert update.status_code == 404
    assert_schema(update.json(), ERROR_SCHEMA)

    # Step 03 - deleting it again fails too
    assert gist_helpers.delete_gist(github, gist_id).status_code == 404

    # Step 04 - and it is not in the list of the user
    assert wait_until(lambda: gist_id not in listed_ids(github)), "the deleted gist is still in the list"


@pytest.mark.e2e
def test_tc_gist_e2e_007_verify_that_a_gist_grows_and_shrinks_one_file_at_a_time(github, gist_ids_to_clean_up):
    first_file = "one.txt"
    first_content = data_factory.file_content()

    # Step 01 - a gist with a single file
    created = gist_helpers.post_gist(github, gist_helpers.build_payload(files={first_file: {"content": first_content}}))
    assert created.status_code == 201
    gist_id = created.json()["id"]
    gist_ids_to_clean_up.append(gist_id)
    assert list(created.json()["files"]) == [first_file]

    # Step 02 - it grows: each update adds a file and the earlier ones keep their content
    expected = {first_file: first_content}
    for name in ("two.txt", "three.txt", "four.txt"):
        content = data_factory.file_content()
        response = gist_helpers.patch_gist(github, gist_id, {"files": {name: {"content": content}}})
        assert response.status_code == 200
        expected[name] = content
        assert {file: item["content"] for file, item in response.json()["files"].items()} == expected

    # Step 03 - what the API stores is what the updates left
    stored = gist_helpers.get_gist(github, gist_id).json()
    assert {file: item["content"] for file, item in stored["files"].items()} == expected

    # Step 04 - it shrinks: each update removes a file, in the reverse order, until one is left
    for name in ("four.txt", "three.txt", "two.txt"):
        response = gist_helpers.patch_gist(github, gist_id, {"files": {name: None}})
        assert response.status_code == 200
        del expected[name]
        assert set(response.json()["files"]) == set(expected)

    # Step 05 - the file of the beginning is still there with its first content
    last = gist_helpers.get_gist(github, gist_id).json()
    assert set(last["files"]) == {first_file}
    assert last["files"][first_file]["content"] == first_content
