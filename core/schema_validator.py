"""Validates API responses against GitHub's official OpenAPI description.

This module complements core/schemas.py. The manual schemas check the fields
required by individual tests, while the OpenAPI description provides an
additional check of response structures and data types. A field is only
reported as missing when the OpenAPI schema marks it as required.

    from core.schema_validator import assert_matches_openapi
    assert_matches_openapi(response)  # raises AssertionError if mismatches are found

When VALIDATE_SCHEMAS=true, the RequestManager also checks each response and
writes the result to the log. Run `python -m core.schema_validator` to see a
summary of the validation results grouped by API module.
"""

import argparse
import re
from collections import defaultdict
from pathlib import Path

from openapi_schema_validator import OAS30Validator
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT4

from config import settings
from core import openapi_spec

SPEC_URI = "urn:github-openapi"
MAX_MESSAGE_CHARACTERS = 120
ERROR_SCHEMA_POINTER = "#/components/schemas/basic-error"
LOG_LINE_PATTERN = re.compile(r"SCHEMA (?P<result>OK|MISMATCH|SKIPPED) \| (?P<operation>\S+ \S+) \| (?P<status>\d+)")

_registries = {}


def _registry(spec):
    key = id(spec)
    if key not in _registries:
        resource = Resource.from_contents(spec, default_specification=DRAFT4)
        _registries[key] = Registry().with_resource(SPEC_URI, resource)
    return _registries[key]


def _describe(error):
    location = ".".join(str(part) for part in error.absolute_path) or "(body)"
    return f"{location}: {error.message[:MAX_MESSAGE_CHARACTERS]}"


# Mismatches of the description that are known and accepted: the description is not accurate there, and
# the real API behaves in the way that the tests expect. Each entry needs a comment with the reason.
KNOWN_MISMATCHES = [
    # `archived_by` is declared nullable next to an allOf, which OpenAPI 3.0 validators ignore, so the null
    # that GitHub returns for a label that is not archived is reported (ticket 40, Labels).
    re.compile(r"(^|\.)archived_by: None"),
]


def _validate(response, spec):
    """Returns (findings, mismatches): findings are an unknown operation or an undocumented status code,
    mismatches are fields of the body that do not match the schema."""
    method = response.request.method.lower()
    path = openapi_spec.request_path(response.request.url)
    template = openapi_spec.find_path_template(spec, path)
    if template is None:
        return [f"{method.upper()} {path} is not in the OpenAPI description"], []

    pointer = openapi_spec.response_schema_pointer(spec, template, method, response.status_code)
    if pointer == openapi_spec.UNDOCUMENTED:
        return [f"status {response.status_code} is not documented for {method.upper()} {template}"], []
    if pointer is None:
        return [], []
    return [], _body_mismatches(response, spec, pointer)


def _body_mismatches(response, spec, pointer):
    try:
        body = response.json()
    except ValueError:
        return ["the response body is not valid JSON"]
    validator = OAS30Validator({"$ref": SPEC_URI + pointer}, registry=_registry(spec))
    return sorted({_describe(error) for error in validator.iter_errors(body)})


def _without_known_mismatches(mismatches):
    return [item for item in mismatches if not any(known.search(item) for known in KNOWN_MISMATCHES)]


def check_openapi(response, spec=None):
    """Returns the list of mismatches between the response and the description (empty when it matches).

    It is also a finding when the status code is not documented for the operation, or the operation
    is not in the description at all.
    """
    findings, mismatches = _validate(response, spec or openapi_spec.load_spec())
    return findings or mismatches


def body_mismatches(response, spec=None):
    """Only the fields of the body that do not match, without the known mismatches of KNOWN_MISMATCHES.
    An undocumented status code or operation is not a body mismatch. This is what the strict mode checks."""
    return _without_known_mismatches(_validate(response, spec or openapi_spec.load_spec())[1])


def check_error_openapi(response, spec=None):
    """Mismatches of the body of an error response (4xx).

    The status code is checked against the schema that the description declares for that operation. GitHub
    answers some errors that the description does not list for the operation (for example 401 on writes), so
    those bodies are checked against the common schema of every error (`basic-error`).
    """
    spec = spec or openapi_spec.load_spec()
    assert 400 <= response.status_code < 500, f"{response.status_code} is not a client error"
    findings, mismatches = _validate(response, spec)
    if findings and "is not documented" in findings[0]:
        return _without_known_mismatches(_body_mismatches(response, spec, ERROR_SCHEMA_POINTER))
    return _without_known_mismatches(findings or mismatches)


def _raise_if(mismatches, response):
    assert not mismatches, (
        f"{response.request.method} {openapi_spec.request_path(response.request.url)} "
        f"-> {response.status_code} does not match the OpenAPI description:\n  - " + "\n  - ".join(mismatches)
    )


def assert_matches_openapi(response, spec=None):
    _raise_if(check_openapi(response, spec), response)


def assert_error_matches_openapi(response, spec=None):
    """The error body matches the description (see check_error_openapi). Also checks that it is a 4xx."""
    _raise_if(check_error_openapi(response, spec), response)


class SchemaMismatchError(AssertionError):
    """Raised by the RequestManager in strict mode (VALIDATE_SCHEMAS=strict)."""


def fail_on_mismatch(response, spec=None):
    """Strict mode: raises SchemaMismatchError when the body does not match. Never raises because the
    description could not be loaded or the operation is not in it: those are findings, not failures."""
    try:
        spec = spec or openapi_spec.load_spec()
        mismatches = body_mismatches(response, spec)
    except openapi_spec.SpecNotAvailable:
        return
    if mismatches:
        raise SchemaMismatchError(
            f"{response.request.method} {openapi_spec.request_path(response.request.url)} "
            f"-> {response.status_code} does not match the OpenAPI description (VALIDATE_SCHEMAS=strict):\n  - "
            + "\n  - ".join(mismatches)
        )


def log_line(response, spec=None):
    """The line that the RequestManager writes when VALIDATE_SCHEMAS=true. It never raises."""
    try:
        spec = spec or openapi_spec.load_spec()
        path = openapi_spec.request_path(response.request.url)
        method = response.request.method.upper()
        template = openapi_spec.find_path_template(spec, path) or path
        mismatches = check_openapi(response, spec)
    except Exception as error:
        return f"SCHEMA SKIPPED | {response.request.method} {response.request.url} | {response.status_code} | {error}"
    result = "OK" if not mismatches else "MISMATCH"
    detail = "" if not mismatches else f" | {len(mismatches)} mismatch(es): {mismatches[0]}"
    return f"SCHEMA {result} | {method} {template} | {response.status_code}{detail}"


def module_of(operation):
    """'GET /repos/{owner}/{repo}/labels/{name}' -> 'labels'; 'POST /gists' -> 'gists'."""
    path = operation.split(" ", 1)[1]
    parts = [part for part in path.split("/") if part]
    if len(parts) > 3 and parts[0] == "repos":
        return parts[3]
    return parts[0] if parts else "(root)"


def summarise_log(text):
    """{module: {"OK": n, "MISMATCH": n, "SKIPPED": n}} from the SCHEMA lines of a log file."""
    summary = defaultdict(lambda: {"OK": 0, "MISMATCH": 0, "SKIPPED": 0})
    for line in text.splitlines():
        match = LOG_LINE_PATTERN.search(line)
        if match:
            summary[module_of(match["operation"])][match["result"]] += 1
    return dict(sorted(summary.items()))


def render_summary(summary):
    lines = ["| Module | Validated | OK | Mismatch | Skipped |", "|---|---|---|---|---|"]
    totals = {"OK": 0, "MISMATCH": 0, "SKIPPED": 0}
    for module, counts in summary.items():
        validated = counts["OK"] + counts["MISMATCH"]
        lines.append(f"| {module} | {validated} | {counts['OK']} | {counts['MISMATCH']} | {counts['SKIPPED']} |")
        for key in totals:
            totals[key] += counts[key]
    lines.append(
        f"| **Total** | **{totals['OK'] + totals['MISMATCH']}** | **{totals['OK']}** | "
        f"**{totals['MISMATCH']}** | **{totals['SKIPPED']}** |"
    )
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Summary of the SCHEMA lines of a log written with VALIDATE_SCHEMAS=true."
    )
    parser.add_argument("log_file", nargs="?", help="log file (default: the newest one of LOG_DIRECTORY)")
    arguments = parser.parse_args(argv)
    log_file = Path(arguments.log_file) if arguments.log_file else None
    if log_file is None:
        candidates = [
            path
            for path in Path(settings.LOG_DIRECTORY).glob("test_run_*.log")
            if "SCHEMA " in path.read_text(encoding="utf-8", errors="replace")
        ]
        if not candidates:
            print(f"No log with SCHEMA lines in '{settings.LOG_DIRECTORY}'. Run with VALIDATE_SCHEMAS=true first.")
            return 1
        log_file = max(candidates, key=lambda path: path.stat().st_mtime)
    summary = summarise_log(log_file.read_text(encoding="utf-8", errors="replace"))
    if not summary:
        print(f"{log_file} has no SCHEMA lines. Was VALIDATE_SCHEMAS=true?")
        return 1
    print(f"Schema validation of {log_file}\n\n{render_summary(summary)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
