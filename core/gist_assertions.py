"""Checks of the Gists tests that compare a Gist returned by the API with the payload that was sent."""
from pytest_check import check


def assert_gist_matches_post_payload(gist, payload):
    """Every comparison is a soft check: a Gist that differs in several things reports all of them."""
    check.equal(gist["description"], payload.get("description"), "description")
    check.is_(gist["public"], payload.get("public", False), "public (private when it is not sent)")
    sent_files = payload["files"]
    check.equal(len(gist["files"]), len(sent_files), f"expected {len(sent_files)} files, got {list(gist['files'])}")
    for name, spec in sent_files.items():
        if name == "":
            continue
        file_was_created = name in gist["files"]
        check.is_true(file_was_created, f"file {name!r} not found in {list(gist['files'])}")
        if file_was_created:
            check.equal(gist["files"][name]["content"], spec["content"], f"content of {name!r}")


def assert_gist_matches_patch_payload(gist, payload, files_before):
    """Every comparison is a soft check: a change that was not applied in several places reports all of them."""
    if "description" in payload:
        check.equal(gist["description"], payload["description"], "description")
    touched_names = set(payload.get("files", {}))

    for name in files_before - touched_names:
        check.is_in(name, gist["files"], f"untouched file {name!r} disappeared")
    for name, spec in payload.get("files", {}).items():
        if spec is None:
            check.is_not_in(name, gist["files"], f"file {name!r} should have been removed")
            continue

        final_name = spec.get("filename", name)
        final_file_exists = final_name in gist["files"]
        check.is_true(final_file_exists, f"file {final_name!r} not found in {list(gist['files'])}")
        if final_name != name:
            check.is_not_in(name, gist["files"], f"old name {name!r} should have disappeared")
        if "content" in spec and final_file_exists:
            check.equal(gist["files"][final_name]["content"], spec["content"], f"content of {final_name!r}")
