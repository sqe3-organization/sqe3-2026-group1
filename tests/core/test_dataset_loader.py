"""Unit tests of core/dataset_loader.py (the data-driven tests read their cases through it)."""
import json

import pytest

from core import dataset_loader
from core.dataset_loader import dataset_params, load_cases, resolve_dynamic_values, slugify

pytestmark = pytest.mark.no_token


@pytest.fixture
def data_directory(tmp_path, monkeypatch):
    monkeypatch.setattr(dataset_loader, "DATA_DIRECTORY", tmp_path)
    return tmp_path


def write_dataset(directory, name, content):
    (directory / name).write_text(json.dumps(content), encoding="utf-8")


def test_load_cases_returns_the_cases_of_the_file(data_directory):
    write_dataset(data_directory, "a.json", [{"id": "TC_X_001", "title": "verify x"}])

    assert load_cases("a.json") == [{"id": "TC_X_001", "title": "verify x"}]


@pytest.mark.parametrize(
    "content, message",
    [
        ({"id": "TC_X_001", "title": "t"}, "non-empty list"),
        ([], "non-empty list"),
        ([{"title": "no id"}], "missing"),
        ([{"id": "TC_X_001"}], "missing"),
        ([{"id": "TC_X_001", "title": "a"}, {"id": "TC_X_001", "title": "b"}], "duplicated case id"),
    ],
    ids=["not_a_list", "empty_list", "no_id", "no_title", "duplicated_id"],
)
def test_load_cases_rejects_a_malformed_dataset(data_directory, content, message):
    write_dataset(data_directory, "bad.json", content)

    with pytest.raises(ValueError, match=message):
        load_cases("bad.json")


def test_dataset_params_builds_ids_from_the_case_id_and_the_title(data_directory):
    write_dataset(data_directory, "a.json", [{"id": "TC_X_001", "title": "Verify that X works!"}])

    (param,) = dataset_params("a.json")

    assert param.id == "TC_X_001-verify_that_x_works"
    assert param.values[0]["id"] == "TC_X_001"


def test_dataset_params_applies_the_markers_of_the_case(data_directory):
    write_dataset(data_directory, "a.json", [{"id": "TC_X_001", "title": "t", "markers": ["smoke", "boundary"]}])

    (param,) = dataset_params("a.json")

    assert [mark.name for mark in param.marks] == ["smoke", "boundary"]


def test_slugify_keeps_only_lowercase_letters_digits_and_underscores():
    assert slugify("  A gist: with 100% 'quotes'  ") == "a_gist_with_100_quotes"


def test_resolve_dynamic_values_replaces_placeholders_in_nested_data():
    payload = {"description": "{{gist_description}}", "files": {"a.txt": {"content": "{{file_content}}"}}, "n": [1, "x"]}

    resolved = resolve_dynamic_values(payload, "TC_GIST_POST_001")

    assert resolved["description"].startswith("qa-pm-gist-post-001-")
    assert resolved["files"]["a.txt"]["content"] not in ("", "{{file_content}}")
    assert resolved["n"] == [1, "x"]


def test_resolve_dynamic_values_generates_a_new_value_each_time():
    first = resolve_dynamic_values("{{gist_description}}", "TC_GIST_POST_001")
    second = resolve_dynamic_values("{{gist_description}}", "TC_GIST_POST_001")

    assert first != second


def test_resolve_dynamic_values_does_not_modify_the_original():
    original = {"description": "{{gist_description}}"}

    resolve_dynamic_values(original, "TC_GIST_POST_001")

    assert original == {"description": "{{gist_description}}"}


def test_resolve_dynamic_values_rejects_an_unknown_placeholder():
    with pytest.raises(ValueError, match="Unknown placeholder"):
        resolve_dynamic_values({"description": "{{not_defined}}"}, "TC_X_001")


@pytest.mark.parametrize(
    "dataset",
    ["gists/post_valid.json", "gists/post_invalid.json", "gists/patch_valid.json", "gists/auth.json", "gists/list.json"],
)
def test_the_datasets_of_the_project_are_valid_and_use_registered_markers(dataset, request):
    registered = {line.split(":")[0].strip() for line in request.config.getini("markers")}

    for param in dataset_params(dataset):
        assert {mark.name for mark in param.marks} <= registered
        resolve_dynamic_values(param.values[0], param.values[0]["id"])  # every placeholder is known
