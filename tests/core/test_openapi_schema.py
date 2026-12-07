"""Unit tests of core/openapi_spec.py and core/schema_validator.py.

They use a mini OpenAPI description (tests/core/fixtures/mini_openapi.json), so they need neither the
network nor the 14 MB description of GitHub.
"""
import json
from pathlib import Path

import pytest
import requests

from core import openapi_spec, schema_validator
from core.schema_validator import assert_matches_openapi, check_openapi, log_line, summarise_log

pytestmark = pytest.mark.no_token

MINI_SPEC_FILE = Path(__file__).parent / "fixtures" / "mini_openapi.json"


@pytest.fixture(scope="module")
def spec():
    return json.loads(MINI_SPEC_FILE.read_text(encoding="utf-8"))


def reply(method, url, status, body=None):
    """A requests.Response that remembers the request that produced it."""
    response = requests.Response()
    response.status_code = status
    response._content = b"" if body is None else json.dumps(body).encode()
    response.request = requests.Request(method, url).prepare()
    return response


GIST = {"id": "abc", "public": False, "description": None, "files": {"a.txt": {"filename": "a.txt", "size": 3}}}


# ----------------------------------------------------------------- finding the operation
@pytest.mark.parametrize(
    "path, template",
    [
        ("/gists", "/gists"),
        ("/gists/public", "/gists/public"),                       # a literal path wins over /gists/{gist_id}
        ("/gists/abc123", "/gists/{gist_id}"),
        ("/repos/me/repo/labels/bug", "/repos/{owner}/{repo}/labels/{name}"),
        ("/users/nobody", None),
        ("/gists/abc/extra", None),
    ],
)
def test_find_path_template_maps_a_concrete_path_to_its_template(spec, path, template):
    assert openapi_spec.find_path_template(spec, path) == template


def test_request_path_removes_the_query_string_and_the_path_of_the_base_url(monkeypatch):
    monkeypatch.setattr(openapi_spec.settings, "BASE_URL", "http://localhost:8000/api")

    assert openapi_spec.request_path("http://localhost:8000/api/gists/abc?per_page=1") == "/gists/abc"


@pytest.mark.parametrize(
    "template, method, status, expected",
    [
        ("/gists/{gist_id}", "get", 200, "#/paths/~1gists~1{gist_id}/get/responses/200/content/application~1json/schema"),
        ("/gists/{gist_id}", "get", 404, "#/components/responses/not_found/content/application~1json/schema"),
        ("/gists/{gist_id}", "get", 304, None),            # documented, without a body
        ("/gists/{gist_id}", "delete", 204, None),
        ("/gists/{gist_id}", "get", 401, openapi_spec.UNDOCUMENTED),
        ("/gists/public", "post", 201, openapi_spec.UNDOCUMENTED),
    ],
)
def test_response_schema_pointer_follows_references_and_reports_undocumented_statuses(
    spec, template, method, status, expected
):
    assert openapi_spec.response_schema_pointer(spec, template, method, status) == expected


# ----------------------------------------------------------------- check_openapi
def test_a_response_that_matches_the_description_has_no_mismatches(spec):
    assert check_openapi(reply("GET", "https://api.github.com/gists/abc", 200, GIST), spec) == []


def test_a_null_value_is_accepted_only_where_the_description_says_nullable(spec):
    nullable = dict(GIST, description=None)
    not_nullable = dict(GIST, id=None)

    assert check_openapi(reply("GET", "https://x/gists/abc", 200, nullable), spec) == []
    assert any(item.startswith("id:") for item in check_openapi(reply("GET", "https://x/gists/abc", 200, not_nullable), spec))


def test_every_wrong_type_is_reported_with_its_location(spec):
    body = dict(GIST, public="yes", files={"a.txt": {"filename": "a.txt", "size": "big"}})

    mismatches = check_openapi(reply("GET", "https://x/gists/abc", 200, body), spec)

    assert any(item.startswith("public:") for item in mismatches)
    assert any(item.startswith("files.a.txt.size:") for item in mismatches)


def test_the_items_of_a_list_are_validated(spec):
    mismatches = check_openapi(reply("GET", "https://x/gists/public?per_page=1", 200, [GIST, dict(GIST, public=1)]), spec)

    assert any(item.startswith("1.public:") for item in mismatches)


def test_an_error_response_is_validated_against_the_shared_error_schema(spec):
    good = reply("GET", "https://x/gists/zzz", 404, {"message": "Not Found", "documentation_url": "u"})
    bad = reply("GET", "https://x/gists/zzz", 404, {"documentation_url": "u"})

    assert check_openapi(good, spec) == []
    assert check_openapi(bad, spec) != []


def test_a_status_that_the_description_does_not_document_is_a_finding(spec):
    mismatches = check_openapi(reply("GET", "https://x/gists/abc", 401, {"message": "Bad credentials"}), spec)

    assert mismatches == ["status 401 is not documented for GET /gists/{gist_id}"]


def test_a_response_without_body_schema_is_accepted(spec):
    assert check_openapi(reply("DELETE", "https://x/gists/abc", 204), spec) == []


def test_an_operation_that_is_not_in_the_description_is_a_finding(spec):
    mismatches = check_openapi(reply("GET", "https://x/users/nobody", 200, {}), spec)

    assert mismatches == ["GET /users/nobody is not in the OpenAPI description"]


def test_a_body_that_is_not_json_is_a_finding(spec):
    response = reply("GET", "https://x/gists/abc", 200)
    response._content = b"<html>"

    assert check_openapi(response, spec) == ["the response body is not valid JSON"]


def test_assert_matches_openapi_lists_every_mismatch_in_the_error(spec):
    response = reply("GET", "https://x/gists/abc", 200, dict(GIST, public="yes"))

    with pytest.raises(AssertionError, match=r"(?s)GET /gists/abc -> 200.*public:"):
        assert_matches_openapi(response, spec)
    assert_matches_openapi(reply("GET", "https://x/gists/abc", 200, GIST), spec)


# ----------------------------------------------------------------- log line and summary
def test_log_line_reports_ok_mismatch_and_skipped_without_raising(spec, monkeypatch):
    ok = log_line(reply("GET", "https://x/gists/abc", 200, GIST), spec)
    mismatch = log_line(reply("GET", "https://x/gists/abc", 200, dict(GIST, public="yes")), spec)
    monkeypatch.setattr(schema_validator.openapi_spec, "load_spec", lambda: (_ for _ in ()).throw(RuntimeError("boom")))
    skipped = log_line(reply("GET", "https://x/gists/abc", 200, GIST))

    assert ok == "SCHEMA OK | GET /gists/{gist_id} | 200"
    assert mismatch.startswith("SCHEMA MISMATCH | GET /gists/{gist_id} | 200 | 1 mismatch(es): public:")
    assert skipped.startswith("SCHEMA SKIPPED | GET https://x/gists/abc | 200 | boom")


@pytest.mark.parametrize(
    "operation, module",
    [
        ("GET /gists/{gist_id}", "gists"),
        ("POST /repos/{owner}/{repo}/labels", "labels"),
        ("GET /repos/{owner}/{repo}/issues/{issue_number}", "issues"),
        ("GET /repos/{owner}/{repo}", "repos"),
        ("GET /search/issues", "search"),
    ],
)
def test_module_of_groups_an_operation_by_the_area_of_the_framework(operation, module):
    assert schema_validator.module_of(operation) == module


def test_summarise_log_counts_the_schema_lines_by_module_and_render_summary_shows_the_totals():
    log = "\n".join([
        "2026 | pc | main | INFO    | SCHEMA OK | GET /gists/{gist_id} | 200",
        "2026 | pc | main | INFO    | SCHEMA MISMATCH | POST /gists | 201 | 1 mismatch(es): x",
        "2026 | pc | main | INFO    | SCHEMA SKIPPED | GET /gists | 200 | boom",
        "2026 | pc | main | DEBUG   | GET /gists -> 200 in 10 ms",
        "2026 | pc | main | INFO    | SCHEMA OK | GET /repos/{owner}/{repo}/labels | 200",
    ])

    summary = summarise_log(log)

    assert summary == {"gists": {"OK": 1, "MISMATCH": 1, "SKIPPED": 1}, "labels": {"OK": 1, "MISMATCH": 0, "SKIPPED": 0}}
    assert "| **Total** | **3** | **2** | **1** | **1** |" in schema_validator.render_summary(summary)


def test_main_prints_the_summary_of_a_log_file_and_fails_when_it_has_no_schema_lines(tmp_path, capsys):
    with_lines = tmp_path / "a.log"
    with_lines.write_text("SCHEMA OK | GET /gists/{gist_id} | 200\n", encoding="utf-8")
    without_lines = tmp_path / "b.log"
    without_lines.write_text("nothing here\n", encoding="utf-8")

    assert schema_validator.main([str(with_lines)]) == 0
    assert "| gists | 1 | 1 | 0 | 0 |" in capsys.readouterr().out
    assert schema_validator.main([str(without_lines)]) == 1


def test_main_without_arguments_reads_the_newest_log_that_has_schema_lines(tmp_path, monkeypatch, capsys):
    import os

    older = tmp_path / "test_run_1.log"
    older.write_text("SCHEMA OK | GET /gists | 200\n", encoding="utf-8")
    newer = tmp_path / "test_run_2.log"
    newer.write_text("SCHEMA OK | GET /gists/{gist_id} | 200\nSCHEMA OK | POST /gists | 201\n", encoding="utf-8")
    unrelated = tmp_path / "test_run_unit_test_run.log"
    unrelated.write_text("no schema lines here\n", encoding="utf-8")
    os.utime(older, (1, 1))
    monkeypatch.setattr(schema_validator.settings, "LOG_DIRECTORY", str(tmp_path))

    assert schema_validator.main([]) == 0
    assert "test_run_2.log" in capsys.readouterr().out


def test_main_without_arguments_fails_when_no_log_has_schema_lines(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(schema_validator.settings, "LOG_DIRECTORY", str(tmp_path))

    assert schema_validator.main([]) == 1
    assert "No log with SCHEMA lines" in capsys.readouterr().out


# ----------------------------------------------------------------- the cache
def test_load_spec_reads_the_cache_once_and_never_downloads_when_the_file_exists(tmp_path, monkeypatch):
    cache = tmp_path / "spec.json"
    cache.write_text(json.dumps({"openapi": "3.0.3", "info": {"version": "9"}, "paths": {}}), encoding="utf-8")
    monkeypatch.setattr(openapi_spec, "download_spec", lambda **_: pytest.fail("it must not download"))

    assert openapi_spec.load_spec(cache)["info"]["version"] == "9"
    cache.unlink()
    assert openapi_spec.load_spec(cache)["info"]["version"] == "9"  # already in memory


def test_load_spec_explains_how_to_update_it_when_it_cannot_be_downloaded(tmp_path, monkeypatch):
    def fail(**_):
        raise OSError("no network")

    monkeypatch.setattr(openapi_spec, "download_spec", fail)

    with pytest.raises(openapi_spec.SpecNotAvailable, match="python -m core.openapi_spec --update"):
        openapi_spec.load_spec(tmp_path / "missing.json")
    with pytest.raises(openapi_spec.SpecNotAvailable, match="does not exist"):
        openapi_spec.load_spec(tmp_path / "missing.json", download_if_missing=False)


class FakeDownload:
    def __init__(self, content):
        self.content = content

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return self.content


def test_download_spec_writes_the_file_and_refuses_content_that_is_not_json(tmp_path, monkeypatch):
    destination = tmp_path / "cache" / "spec.json"
    monkeypatch.setattr(openapi_spec.urllib.request, "urlopen", lambda *a, **k: FakeDownload(b'{"openapi": "3.0.3"}'))

    assert openapi_spec.download_spec("https://example.test/spec.json", destination) == destination
    assert json.loads(destination.read_text(encoding="utf-8")) == {"openapi": "3.0.3"}

    monkeypatch.setattr(openapi_spec.urllib.request, "urlopen", lambda *a, **k: FakeDownload(b"<html>"))
    with pytest.raises(ValueError):
        openapi_spec.download_spec("https://example.test/spec.json", destination)
    assert json.loads(destination.read_text(encoding="utf-8")) == {"openapi": "3.0.3"}  # the cache is intact


def test_main_summarises_the_cached_description(tmp_path, monkeypatch, capsys):
    cache = tmp_path / "spec.json"
    cache.write_text(MINI_SPEC_FILE.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(openapi_spec.settings, "OPENAPI_CACHE_FILE", str(cache))

    assert openapi_spec.main([]) == 0
    assert "4 paths | 6 operations" in capsys.readouterr().out
