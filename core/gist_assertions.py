"""Assertions for validating Gist responses against request payloads."""

def assert_gist_matches_post_payload(gist, payload):
    """Verify that a created Gist matches the POST request payload."""
    assert gist["description"] == payload.get("description"), (
        "description"
    )

    assert gist["public"] is payload.get("public", False), (
        "public (private when it is not sent)"
    )

    sent_files = payload["files"]

    assert len(gist["files"]) == len(sent_files), (
        f"expected {len(sent_files)} files, "
        f"got {list(gist['files'])}"
    )

    for name, spec in sent_files.items():
        if name == "":
            continue

        assert name in gist["files"], (
            f"file {name!r} not found in {list(gist['files'])}"
        )

        assert gist["files"][name]["content"] == spec["content"], (
            f"content of {name!r}"
        )


def assert_gist_matches_patch_payload(gist, payload, files_before):
    """Verify that a Gist reflects the changes sent in a PATCH request."""
    if "description" in payload:
        assert gist["description"] == payload["description"], (
            "description"
        )

    touched_names = set(payload.get("files", {}))

    for name in files_before - touched_names:
        assert name in gist["files"], (
            f"untouched file {name!r} disappeared"
        )

    for name, spec in payload.get("files", {}).items():
        if spec is None:
            assert name not in gist["files"], (
                f"file {name!r} should have been removed"
            )
            continue

        final_name = spec.get("filename", name)

        assert final_name in gist["files"], (
            f"file {final_name!r} not found in {list(gist['files'])}"
        )

        if final_name != name:
            assert name not in gist["files"], (
                f"old name {name!r} should have disappeared"
            )

        if "content" in spec:
            assert gist["files"][final_name]["content"] == spec["content"], (
                f"content of {final_name!r}"
            )
