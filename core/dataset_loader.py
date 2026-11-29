
"""Loads and validates test datasets from the data/ directory."""

import json
import re
from pathlib import Path

import pytest

from core import data_factory

DATA_DIRECTORY = Path(__file__).resolve().parents[1] / "data"

REQUIRED_CASE_FIELDS = ("id", "title")

DYNAMIC_VALUES = {
    "{{gist_description}}": data_factory.gist_description,
    "{{file_content}}": lambda case_id: data_factory.file_content(),
}


def load_cases(relative_path):
    """Read and validate a dataset containing a list of test cases."""
    file_path = DATA_DIRECTORY / relative_path

    cases = json.loads(file_path.read_text(encoding="utf-8"))

    if not isinstance(cases, list) or not cases:
        raise ValueError(
            f"{relative_path}: a dataset must be a non-empty list of cases"
        )

    seen_ids = set()

    for position, case in enumerate(cases, start=1):
        if not isinstance(case, dict):
            raise ValueError(
                f"{relative_path}: case {position} must be a JSON object"
            )

        missing = [
            field for field in REQUIRED_CASE_FIELDS if field not in case
        ]

        if missing:
            raise ValueError(
                f"{relative_path}: case {position} is missing {missing}"
            )

        if case["id"] in seen_ids:
            raise ValueError(
                f"{relative_path}: duplicated case id {case['id']}"
            )

        seen_ids.add(case["id"])

    return cases


def slugify(text):
    """Convert a test title into a readable pytest identifier."""
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def dataset_params(relative_path):
    """Create pytest parameters from the cases in a JSON dataset."""
    params = []

    for case in load_cases(relative_path):
        marks = [
            getattr(pytest.mark, name)
            for name in case.get("markers", [])
        ]

        params.append(
            pytest.param(
                case,
                id=f"{case['id']}-{slugify(case['title'])}",
                marks=marks,
            )
        )

    return params


def resolve_dynamic_values(value, case_id):
    """Replace registered placeholders with generated values."""
    if isinstance(value, dict):
        return {
            key: resolve_dynamic_values(item, case_id)
            for key, item in value.items()
        }

    if isinstance(value, list):
        return [
            resolve_dynamic_values(item, case_id)
            for item in value
        ]

    if (
        isinstance(value, str)
        and value.startswith("{{")
        and value.endswith("}}")
    ):
        if value not in DYNAMIC_VALUES:
            raise ValueError(
                f"Unknown placeholder {value}; "
                f"known: {sorted(DYNAMIC_VALUES)}"
            )

        return DYNAMIC_VALUES[value](case_id.lower())

    return value
