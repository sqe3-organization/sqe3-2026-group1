# Schema validation against the OpenAPI description of GitHub

## What it does

`core/schemas.py` contains schemas written by hand (`GIST_SCHEMA`, `ISSUE_SCHEMA`, etc.). They check the fields that a test needs, but someone has to write and update them.

GitHub publishes the description of its whole API in the repository [github/rest-api-description](https://github.com/github/rest-api-description). The framework downloads this description and validates responses against the schema declared for each operation and status code. This provides an additional validation layer without requiring manually written schemas for every OpenAPI operation.

The existing schemas are still used because the official description does not always declare which fields are required.

```python
from core.schema_validator import assert_matches_openapi

response = github.get(Endpoints.gist(gist["id"]))
assert response.status_code == 200
assert_matches_openapi(response)  # The operation is found from the request method and URL
```

## Tools considered

| Tool | What it is | Decision |
|---|---|---|
| `jsonschema` | JSON Schema validator (already used for `core/schemas.py`) | Kept for the schemas written by hand. It does not interpret `nullable` as OpenAPI 3.0 does. |
| `openapi-schema-validator` | Validator for the OpenAPI 3.0 schema dialect (`OAS30Validator`) | **Chosen** for the official description. |
| `openapi-core` | Validates complete requests and responses against a description | Heavier than needed because only response body validation was required. |
| Pydantic | Typed models | Would require models to be written and maintained by hand, like `core/schemas.py`. |
| Schemathesis | Generates test cases from a description | More focused on automatic test generation than on validating responses in existing tests. |
| Genson | Infers a schema from examples | Useful for starting a hand-written schema, but the result is an inference rather than an official contract. |

## Retrieving the description

| | |
|---|---|
| Source | `descriptions/api.github.com/api.github.com.json` from `github/rest-api-description` |
| Pinned to | The commit specified in `OPENAPI_SPEC_URL` (`config/settings.py`), so the results can be reproduced |
| Content | OpenAPI 3.0.3, API description version 1.1.4, 845 paths, 1,288 operations, approximately 14.5 MB |
| Not used | The dereferenced version (approximately 80 MB) |

```bash
python -m core.openapi_spec --update     # Downloads it to .cache/openapi/ (in .gitignore)
python -m core.openapi_spec              # Shows the version, paths and operations
```

The description is downloaded once and stored in `.cache/openapi/`. Subsequent executions reuse the local copy instead of downloading it again.

If a test that needs the description cannot find it and cannot download it, it is skipped with the reason rather than failed.

## How a response is checked

1. `core/openapi_spec.py` maps the concrete request path to its template (`/gists/abc` to `/gists/{gist_id}`). A literal path such as `/gists/public` takes precedence over a parameterized template.
2. It builds a JSON pointer to the schema for the request method and response status, following `$ref` references when the description shares a response schema (for example, the 404 response used by multiple endpoints).
3. `core/schema_validator.py` validates the response body with `OAS30Validator`, which resolves references in the description, and reports mismatches with the location of the field (for example, `files.a.txt.size: ...`).

Two additional findings are also reported as mismatches:

- A status code that the description does not list for the operation.
- An operation that is not present in the description.

## Modes

Three validation modes are available.

| Mode | How | Result |
|---|---|---|
| In a test | `assert_matches_openapi(response)` | The test fails and lists the mismatches. Used by the tests of `tests/gists/test_gists_openapi.py`, `tests/labels/test_labels_openapi.py` and `tests/milestones/test_milestones_openapi.py`. |
| In a test, for an error | `assert_error_matches_openapi(response)` | Checks the body of a 4xx response: against the schema of the operation, or against `basic-error` when the description does not list that status (for example 401 on writes). |
| In the whole run, log only | `VALIDATE_SCHEMAS=true` | Every response is checked and one `SCHEMA OK`, `SCHEMA MISMATCH` or `SCHEMA SKIPPED` line is written to the log. The test does not fail. |
| In the whole run, strict | `VALIDATE_SCHEMAS=strict` | Same, and the test (or fixture) that made a request whose body does not match fails with `SchemaMismatchError`. An undocumented status code, an operation that is not in the description or a description that cannot be loaded are not failures. |

Strict mode needs the description in `.cache/` (`python -m core.openapi_spec --update`). The known and accepted
mismatches are in `KNOWN_MISMATCHES` (`core/schema_validator.py`), each one with the reason; any other mismatch fails.

The commands used are:

```powershell
# Enable automatic schema validation
$env:VALIDATE_SCHEMAS = "true"

# Run the Gists tests
pytest tests/gists -v

# Generate the validation summary
python -m core.schema_validator
```

The summary groups validation results by API module using the execution log.

The explicit check is a hard assertion, like `assert_schema`. The document [fail-fast-and-soft-assertions.md](fail-fast-and-soft-assertions.md) explains why soft checks are used for independent details of one response, while schema validation on an incorrect response can add noise. The mismatches detected within one response are still listed together in one message.

## Validation results

The implementation was tested at three levels:

**Unit tests**

The local OpenAPI fixture allows the validator to be tested without downloading the complete GitHub description. All 37 tests in `tests/core/test_openapi_schema.py` passed. They cover validation logic, path resolution, status codes, error handling, logging and summary generation.

**Integration tests**

The three tests in `tests/gists/test_gists_openapi.py` passed. They validate real GitHub API responses for creating a Gist, reading a Gist and requesting a non-existent Gist.

**Gists test suite**

The complete Gists test suite was executed with automatic schema validation enabled. The run finished with 41 passed tests.

The validation summary generated from the execution log recorded:

| Module | Validated | OK | Mismatch | Skipped |
|---|---:|---:|---:|---:|
| Gists | 127 | 124 | 3 | 0 |
| Users | 2 | 2 | 0 | 0 |
| **Total** | **129** | **126** | **3** | **0** |

The three mismatches were identified in the Gists module:

| Method | Endpoint | Status | Finding |
|---|---|---:|---|
| POST | `/gists` | 401 | Status code not documented |
| POST | `/gists` | 401 | Status code not documented |
| GET | `/gists` | 401 | Status code not documented |

All three findings correspond to HTTP 401 Unauthorized responses. The OpenAPI description used by the validator does not document status code 401 for these operations.

These responses were therefore reported as schema mismatches. However, they did not cause the Gists test suite to fail because automatic validation records mismatches without interrupting test execution.

The results show that most responses matched the official description, while also identifying cases where the documented API behavior did not cover the responses returned by GitHub.

## Limits

- **The description declares types, but not always required fields.** `gist-simple`, the response schema used by `GET /gists/{gist_id}`, has no `required` list, so a missing field is not detected. This is why the manually written schemas are kept: they check required fields, while the official description checks the types of documented fields.
- **`nullable` is an OpenAPI 3.0 keyword.** It is used in more than 4,000 places in the description. A plain JSON Schema validator reports `null` as an error in cases where the description allows it. `OAS30Validator` handles this behavior.
- **The description can differ from the real API.** A mismatch is a finding that needs review. It can indicate a change in GitHub's behavior or an inaccuracy in its published description. The response and documentation should be reviewed before deciding whether a test or schema needs to change.
- **The first use downloads approximately 14.5 MB.** In a CI job, the `.cache/openapi/` directory should be cached to avoid repeated downloads.

## Files

| File | Responsibility |
|---|---|
| `core/openapi_spec.py` | Downloads, caches and looks up the OpenAPI description. |
| `core/schema_validator.py` | Validates responses, writes validation log lines and generates summaries. |
| `tests/core/test_openapi_schema.py` | Unit tests using `tests/core/fixtures/mini_openapi.json`, without requiring network access. |
| `tests/gists/test_gists_openapi.py` | `TC_GIST_SCHEMA_001` to `003`, which validate responses against the real OpenAPI description. |
| `config/settings.py` | Defines `OPENAPI_SPEC_URL`, `OPENAPI_CACHE_FILE` and `VALIDATE_SCHEMAS`. |
| `core/request_manager.py` | Integrates automatic schema validation into request logging. |
| `tests/conftest.py` | Provides a session-scoped fixture to load the OpenAPI description. |
| `requirements.txt` | Includes `openapi-schema-validator==0.9.0`. |
