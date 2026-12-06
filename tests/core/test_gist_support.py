"""Unit tests of core/gist_assertions.py and core/gist_helpers.py, with a fake client (no network)."""
import pytest

from core import gist_helpers
from core.gist_assertions import assert_gist_matches_patch_payload, assert_gist_matches_post_payload

pytestmark = pytest.mark.no_token


def gist(files, description="d", public=False):
    return {"id": "g1", "description": description, "public": public,
            "files": {name: {"content": content} for name, content in files.items()}}


def test_post_assertion_accepts_a_gist_that_reflects_the_payload():
    payload = {"description": "d", "public": True, "files": {"a.txt": {"content": "x"}}}

    assert_gist_matches_post_payload(gist({"a.txt": "x"}, public=True), payload)


def test_post_assertion_expects_a_private_gist_when_public_was_not_sent(take_soft_failures):
    payload = {"description": "d", "files": {"a.txt": {"content": "x"}}}

    assert_gist_matches_post_payload(gist({"a.txt": "x"}, public=False), payload)
    assert not take_soft_failures()

    assert_gist_matches_post_payload(gist({"a.txt": "x"}, public=True), payload)
    failures = take_soft_failures()
    assert len(failures) == 1
    assert "public" in failures[0]


def test_post_assertion_expects_no_description_when_none_was_sent():
    payload = {"public": False, "files": {"a.txt": {"content": "x"}}}

    assert_gist_matches_post_payload(gist({"a.txt": "x"}, description=None), payload)


@pytest.mark.parametrize(
    "returned, expected_failure",
    [
        (gist({"a.txt": "other"}), "content of 'a.txt'"),
        (gist({"b.txt": "x"}), "file 'a.txt' not found"),
        (gist({"a.txt": "x", "b.txt": "x"}), "expected 1 files"),
        (gist({"a.txt": "x"}, "wrong"), "description"),
    ],
    ids=["different_content", "different_name", "extra_file", "different_description"],
)
def test_post_assertion_detects_a_gist_that_differs_from_the_payload(returned, expected_failure, take_soft_failures):
    payload = {"description": "d", "public": False, "files": {"a.txt": {"content": "x"}}}

    assert_gist_matches_post_payload(returned, payload)

    failures = take_soft_failures()
    assert len(failures) == 1
    assert expected_failure in failures[0]


def test_post_assertion_reports_every_difference_together(take_soft_failures):
    payload = {"description": "d", "public": True, "files": {"a.txt": {"content": "x"}}}

    assert_gist_matches_post_payload(gist({"a.txt": "other"}, description="wrong", public=False), payload)

    failures = take_soft_failures()
    assert len(failures) == 3
    assert "description" in failures[0]
    assert "public" in failures[1]
    assert "content of 'a.txt'" in failures[2]


def test_post_assertion_only_counts_files_when_the_filename_was_empty():
    payload = {"description": "d", "public": False, "files": {"": {"content": "x"}}}

    assert_gist_matches_post_payload(gist({"gistfile1.txt": "x"}), payload)


def test_patch_assertion_accepts_an_updated_description_and_content():
    payload = {"description": "new", "files": {"a.txt": {"content": "y"}}}

    assert_gist_matches_patch_payload(gist({"a.txt": "y", "keep.txt": "k"}, "new"), payload, {"a.txt", "keep.txt"})


def test_patch_assertion_accepts_a_rename_and_a_removal():
    rename = {"files": {"a.txt": {"filename": "b.txt"}}}
    removal = {"files": {"a.txt": None}}

    assert_gist_matches_patch_payload(gist({"b.txt": "x", "keep.txt": "k"}), rename, {"a.txt", "keep.txt"})
    assert_gist_matches_patch_payload(gist({"keep.txt": "k"}), removal, {"a.txt", "keep.txt"})


@pytest.mark.parametrize(
    "payload, returned, expected_failures",
    [
        (
            {"files": {"a.txt": {"filename": "b.txt"}}},
            gist({"a.txt": "x", "keep.txt": "k"}),
            ["file 'b.txt' not found", "old name 'a.txt' should have disappeared"],
        ),
        (
            {"files": {"a.txt": {"filename": "b.txt"}}},
            gist({"a.txt": "x", "b.txt": "x", "keep.txt": "k"}),
            ["old name 'a.txt' should have disappeared"],
        ),
        (
            {"files": {"a.txt": None}},
            gist({"a.txt": "x", "keep.txt": "k"}),
            ["file 'a.txt' should have been removed"],
        ),
        (
            {"files": {"a.txt": {"content": "y"}}},
            gist({"a.txt": "x", "keep.txt": "k"}),
            ["content of 'a.txt'"],
        ),
        (
            {"description": "new"},
            gist({"a.txt": "x", "keep.txt": "k"}, "old"),
            ["description"],
        ),
        (
            {"description": "new"},
            gist({"a.txt": "x"}, "new"),
            ["untouched file 'keep.txt' disappeared"],
        ),
    ],
    ids=["rename_not_applied", "old_name_still_there", "file_not_removed", "content_not_updated",
         "description_not_updated", "untouched_file_disappeared"],
)
def test_patch_assertion_detects_a_change_that_was_not_applied(payload, returned, expected_failures, take_soft_failures):
    assert_gist_matches_patch_payload(returned, payload, {"a.txt", "keep.txt"})

    failures = take_soft_failures()
    assert len(failures) == len(expected_failures)
    for failure, expected_failure in zip(failures, expected_failures, strict=True):
        assert expected_failure in failure


def test_patch_assertion_reports_every_change_that_was_not_applied_together(take_soft_failures):
    payload = {"description": "new", "files": {"a.txt": {"filename": "b.txt"}}}

    assert_gist_matches_patch_payload(gist({"a.txt": "x", "keep.txt": "k"}, "old"), payload, {"a.txt", "keep.txt"})

    failures = take_soft_failures()
    assert len(failures) == 3
    assert "description" in failures[0]
    assert "file 'b.txt' not found" in failures[1]
    assert "old name 'a.txt' should have disappeared" in failures[2]


def test_build_payload_has_two_files_and_is_private_by_default():
    payload = gist_helpers.build_payload()

    assert payload["public"] is False
    assert set(payload["files"]) == {gist_helpers.MAIN_FILE, gist_helpers.SECOND_FILE}
    assert payload["description"].startswith(gist_helpers.TEST_PREFIX)


def test_build_payload_keeps_the_values_it_receives():
    payload = gist_helpers.build_payload("mine", True, {"x.txt": {"content": "c"}}, extra_field=1)

    assert payload == {"description": "mine", "public": True, "files": {"x.txt": {"content": "c"}}, "extra_field": 1}


def test_create_gist_returns_the_created_gist(fake_client, make_response):
    client = fake_client(make_response(201, {"id": "abc"}))

    created = gist_helpers.create_gist(client, "tc_gist_get_001", public=True)

    assert created == {"id": "abc"}
    method, path, kwargs = client.calls[0]
    assert (method, path) == ("POST", "/gists")
    assert kwargs["json"]["public"] is True
    assert kwargs["json"]["description"].startswith("qa-pm-gist-get-001-")


def test_create_gist_fails_the_precondition_when_the_api_does_not_return_201(fake_client, make_response):
    client = fake_client(make_response(403, {"message": "Forbidden"}))

    with pytest.raises(AssertionError, match="403"):
        gist_helpers.create_gist(client, "tc_gist_get_001")


def test_get_patch_delete_and_list_use_the_gist_endpoints(fake_client, make_response):
    client = fake_client()

    gist_helpers.get_gist(client, "g1")
    gist_helpers.patch_gist(client, "g1", {"description": "x"})
    gist_helpers.delete_gist(client, "g1")
    gist_helpers.list_gists(client, params={"per_page": 1})
    gist_helpers.list_gists(client, "/gists/public")

    assert [(method, path) for method, path, _ in client.calls] == [
        ("GET", "/gists/g1"), ("PATCH", "/gists/g1"), ("DELETE", "/gists/g1"),
        ("GET", "/gists"), ("GET", "/gists/public"),
    ]


def test_cleanup_gists_deletes_every_id_and_empties_the_list(fake_client, make_response):
    client = fake_client(make_response(204), make_response(404, {"message": "Not Found"}))
    ids = ["a", "b"]

    gist_helpers.cleanup_gists(client, ids)

    assert [path for _, path, _ in client.calls] == ["/gists/a", "/gists/b"]
    assert ids == []


def test_remove_leftover_gists_deletes_only_the_gists_with_the_test_prefix(fake_client, make_response, monkeypatch):
    monkeypatch.setattr(gist_helpers.settings, "TOKEN", "token")
    listing = [
        {"id": "mine", "description": "qa-pm-gist-post-001-abc"},
        {"id": "other", "description": "my real gist"},
        {"id": "nodesc", "description": None},
    ]
    client = fake_client(make_response(200, listing))

    gist_helpers.remove_leftover_gists(client)

    deletes = [path for method, path, _ in client.calls if method == "DELETE"]
    assert deletes == ["/gists/mine"]


def test_remove_leftover_gists_does_nothing_without_a_token(fake_client, monkeypatch):
    monkeypatch.setattr(gist_helpers.settings, "TOKEN", "")
    client = fake_client()

    gist_helpers.remove_leftover_gists(client)

    assert client.calls == []


def test_remove_leftover_gists_stops_when_the_listing_fails(fake_client, make_response, monkeypatch):
    monkeypatch.setattr(gist_helpers.settings, "TOKEN", "token")
    client = fake_client(make_response(403, {"message": "Forbidden"}))

    gist_helpers.remove_leftover_gists(client)

    assert [method for method, _, _ in client.calls] == ["GET"]
