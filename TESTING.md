# GitHub Issues API - pytest framework 

API tests for the **Issues** feature of the GitHub REST API.

| Piece | Tool |
|---|---|
| HTTP client | requests |
| Test runner + hooks (fixtures) | pytest |
| Assertions | plain `assert` (pytest assertion rewriting); soft checks with pytest-check |
| Parameter types | jsonschema |
| Test data | Faker |
| Config / secrets | python-dotenv (`.env`) |
| Reports | pytest-html, JUnit XML |
| Load tests (optional) | Locust, started by pytest |

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows  (source .venv/bin/activate on Linux/macOS)
pip install -r requirements.txt
copy .env.example .env          # then paste the token in GITHUB_TOKEN
```

The token is a fine-grained PAT with **Issues: read and write** only on the test repository. `.env` is in `.gitignore`.
Without a token, only the tests marked `no_token` and the POCs run; the rest are skipped.

## Run

```bash
pytest                                   # everything
pytest tests/poc                         # proofs of concept (no token needed)
pytest -m smoke                          # smoke stage: one happy path per endpoint
pytest -m regression                     # regression stage: every test of the areas
pytest -m "p1 or p2"                     # by priority (p1 high, p2 medium, p3 low)
pytest -m "negative or boundary"         # by type of test
pytest -m "labels and p1"                # by area and priority
pytest --html=reports/report.html --self-contained-html --junitxml=reports/junit.xml
pip install -r requirements-performance.txt   # Locust, only for the performance tests
make test-performance                    # load profiles with thresholds, see docs/performance-testing.md
```

### Fail-fast

By default a run reports every failing test. To stop earlier:

```bash
pytest -m smoke -x                       # stop at the first failed test
pytest -m regression --maxfail=5         # stop after five failed tests
```

With `-n` (pytest-xdist) the tests already running in other workers still finish. More in [docs/fail-fast-and-soft-assertions.md](docs/fail-fast-and-soft-assertions.md).

### CI and CT

Every pull request runs `ruff check .`, the collection of all the tests and `pytest tests/core -n 4` (CI). After the merge, every weekday and on demand, the API tests run against GitHub with the repository secret `TEST_GITHUB_TOKEN` (CT), and the reports are kept as artifacts. See [docs/continuous-integration.md](docs/continuous-integration.md).

## Logs and report

Every run writes a log file in `logs/` (console and file, level set by `LOG_LEVEL` in `.env`). A report can be generated from it:

```bash
LOG_LEVEL=DEBUG pytest                   # DEBUG also records every request and its time
python -m core.log_report                # report of the newest log, saved in reports/
python -m core.api_coverage              # API coverage of the newest DEBUG log, saved in reports/
```

How the API coverage is measured, and the results of the last measurement, are in [docs/api-coverage.md](docs/api-coverage.md).

The conventions (levels, format, wording, what is never logged) are in [docs/logger-conventions.md](docs/logger-conventions.md).

## Structure

```
config/settings.py      variables from .env, endpoints and constants
core/api_client.py      requests.Session with base URL, headers and token
core/assertions.py      common checks, schema validation, error checks
core/schemas.py         issue and error JSON schemas
core/data_factory.py    random data with Faker
core/issue_helpers.py   pre/postconditions (create, close, lock, cleanup, wait_until)
core/classification.py  rules that give each test its area, type, priority and stage
tests/conftest.py       fixtures (hooks) shared by all tests
tests/poc/              proofs of concept of requests and pytest
tests/issues/           one file per endpoint: auth, post, patch, get, lock, e2e
```

## Conventions

- Files `test_<endpoint>.py`; functions `test_<tc_id>_verify_that_...`, so the Lab 1 ID shows in the report.
- Markers written in the tests: `smoke`, `negative`, `boundary`, `e2e`, `no_token`. Added automatically when pytest collects the tests: `happy_path`, `p1`, `p2`, `p3`, `regression` and the area (`issues`, `labels`...). All are declared in `pytest.ini` (`--strict-markers` on). The rules are in [docs/test-organization.md](docs/test-organization.md).
- Every test checks status code, headers, body and, where it applies, schema and data integrity (a second GET).
- Shared helpers that verify several independent things use soft checks (`pytest-check`): the test reports every difference, not only the first. Checks that depend on a previous one (status code, schema) stay as plain `assert`.
- Each test creates its own data through fixtures and cleans it up after `yield`. GitHub does not allow deleting issues, so cleanup closes them as `not_planned`.

---

# Labels and Milestones

API tests for the **Labels** and **Milestones** features, migrated from the Lab 2 Postman collection: 49 test cases (20 for Labels and 29 for Milestones). They use the same framework as the Issues tests.

## Setup for these tests

Each member tests in their own repository, so `.env` must point to it:

```
OWNER=<your GitHub user>
REPO=<your test repository>
GITHUB_TOKEN=<token with write access to Issues on that repository>
```

Labels and milestones are managed with the **Issues** permission of a fine-grained token. The repository must be public: the authentication tests read the result without a token.

## Run

```bash
pytest tests/labels tests/milestones                   # all the Labels and Milestones tests
pytest tests/labels                                    # only Labels
pytest tests/milestones -m "negative or boundary"      # by type of test
pytest tests/labels tests/milestones -m e2e            # chained flows
pytest tests/labels tests/milestones -k openapi        # responses against the OpenAPI description
pytest tests/poc/test_poc_labels_milestones.py         # proofs of concept
```

## Structure

```
core/label_helpers.py        create / rename / delete / cleanup of labels
core/milestone_helpers.py    create / delete / cleanup of milestones
core/label_assertions.py     checks shared by the Labels tests
core/xdist_worker.py         tells whether the code runs inside a pytest-xdist worker
tests/labels/conftest.py     fixtures: label_names_to_clean_up, existing_label, deleted_label, renamed_label
tests/milestones/conftest.py fixtures: milestone_numbers_to_clean_up, existing_milestone, deleted_milestone
tests/labels/                test_labels_post, get, patch, delete, auth, e2e, openapi
tests/milestones/            test_milestones_post, get, patch, delete, auth, e2e, openapi
```

## Notes

- Every test creates its own data with the prefix `qa-pm-` and deletes it after `yield` (labels and milestones can be deleted through the API, unlike issues). A session fixture also removes any `qa-pm-` leftovers before and after the run. Inside a pytest-xdist worker (`-n`) that session sweep is skipped, because every worker has its own session and would delete the data of the others; each test still cleans up what it created.
- The read-only milestone tests share three milestones created once by the `read_only_milestones` module fixture in `test_milestones_get.py`.
- `TC_LABEL_POST_002` fails on purpose: the endpoint accepts a label without color (201) instead of the 422 expected in Lab 1. The expected result was not changed.
- `TC_LABEL_E2E_*` and `TC_MILESTONE_E2E_*` chain several requests (lifecycle, labels and milestones of an issue). `TC_LABEL_SCHEMA_*` and `TC_MILESTONE_SCHEMA_*` check the responses against the official OpenAPI description, like the Gists ones; a failure there is a finding to review, see [docs/schema-validation.md](docs/schema-validation.md).
- Test cases `*_AUTH_*` and `*_PERM_*` were added after the feedback of Group 2; they are not in the Lab 1 table.

---

# Gists

API tests for the **Gists** feature, migrated from the Lab 2 Postman collection.

The suite includes 21 original test cases, plus the cases added after Group 2 feedback: `TC_GIST_AUTH_001` and `TC_GIST_PATCH_006`. It also includes a second version of `TC_GIST_PATCH_004`, which repeats the rename-then-remove sequence from the Postman collection.

---

# Schema validation (OpenAPI)

The responses can be checked against the official OpenAPI description of GitHub. It is downloaded once to `.cache/openapi/` (not committed):

```bash
pip install -r requirements.txt
python -m core.openapi_spec --update
pytest tests/gists/test_gists_openapi.py
VALIDATE_SCHEMAS=true pytest tests/gists     # log only
VALIDATE_SCHEMAS=strict pytest tests/gists   # also fails the test whose response does not match
python -m core.schema_validator
```

On Windows PowerShell, enable automatic validation with:

```powershell
$env:VALIDATE_SCHEMAS = "true"
pytest tests/gists
```

With `-n` (pytest-xdist), run `python -m core.openapi_spec --update` first, so the workers do not download it at the same time.

See [docs/schema-validation.md](docs/schema-validation.md) for the method and its limits.

## Setup for these tests

Gists belong to the user account, not to a repository, so `OWNER` and `REPO` are not used.

The `.env` file only needs:

```env
GITHUB_TOKEN=<token that can create, update and delete Gists>
```

The token must have the following permissions:

- **Fine-grained personal access token:** `Gists` user permissions with `write` access.
- **Personal access token (classic):** `gist` scope.

If a fine-grained token returns `401` or `403`, check its permissions before trying a classic token with the `gist` scope.

See the [official GitHub Gists API documentation](https://docs.github.com/en/rest/gists/gists).

## Run

```bash
pytest tests/gists                                  # All the Gists tests
pytest tests/gists -m "negative or boundary"        # By test type
pytest tests/gists/test_gists_patch.py -k patch_004 # One test case
pytest tests/poc/test_poc_gists.py                  # Proofs of concepts
```

## Structure

```text
core/gist_helpers.py         Create, get, delete and cleanup of Gists
core/assertions.py           Shared response and error assertions
tests/gists/conftest.py      Fixtures: gist_ids_to_clean_up, existing_gist,
                             existing_public_gist and deleted_gist
tests/gists/                 Gists tests: POST, GET, PATCH, DELETE and auth
tests/poc/test_poc_gists.py  Proofs of concepts for Gists
```

## Notes

- Every test creates its own Gist with the `qa-pm-` description prefix and cleans it up after execution. A session fixture also removes leftover test Gists before and after the test session.
- A `404` response is accepted during cleanup because some tests delete their Gist as part of the test itself.
- A 0.5-second pause after each test follows the same idea as Newman `--delay-request 500` and helps reduce the risk of secondary rate limits when creating content.
- The default Gist fixture contains **two files** (`hello.py` and `keep.txt`). Keeping a second file allows tests to remove one without leaving the Gist empty, which GitHub does not accept.
- Tests for `422` responses check the status code, error schema and message content. Exact message text can be added once confirmed against the actual GitHub response.
- Public Gists can be retrieved without authentication. Creating, updating and deleting Gists requires an authenticated client.

---

# Repositories

API tests for the **Repositories** feature, migrated from the Lab 2 Postman collection (29 original CRUD and E2E test cases) plus 4 metadata E2E flows (`TC_REPO_E2E_003` to `006`).

## Setup for these tests

The Repositories tests require a classic token with `repo` and `delete_repo` scopes plus an existing private repository for read-only tests (`READ_REPO`). Optional secondary tokens exercise permission boundaries:

```env
OWNER=<your GitHub user>
READ_REPO=<existing private repository used by read-only GET tests>
GITHUB_TOKEN=<classic token with repo and delete_repo scopes>
TOKEN_REPO_ONLY=<optional: classic token with repo scope only, no delete_repo>
TOKEN_NO_ADMIN=<optional: fine-grained token without Administration write access>
```

If `TOKEN_REPO_ONLY` or `TOKEN_NO_ADMIN` is empty, only the permission tests that depend on them (`POST_009`, `PATCH_006`, `DELETE_003`, `E2E_002`) are skipped automatically.

## Run

```bash
pytest tests/repositories                                # all Repositories tests
pytest tests/repositories -m smoke                       # smoke stage: POST, GET, PATCH and DELETE happy paths
pytest tests/repositories -m no_token                    # unauthenticated / invalid-token checks (no GITHUB_TOKEN needed)
pytest tests/repositories -m "negative or e2e"           # negative and end-to-end flows
pytest tests/poc/test_poc_repositories.py                # proof of concept
```

## Structure

```text
core/repo_helpers.py                          safe create, delete, cleanup and leftover sweep (qa-pm- prefix guard)
tests/repositories/conftest.py                fixtures: shared_public_repo, shared_patch_repo, patch_repo, delete_target_repo
tests/repositories/                           POST, GET, PATCH, DELETE, E2E and metadata E2E suites
tests/core/test_repo_helpers_cleanup.py       offline unit tests for repo cleanup safety and xdist guard
```

## Notes

- Every created repository uses the `qa-pm-` prefix and is never allowed to touch `READ_REPO`. In sequential runs, `leftovers_cleanup` sweeps `qa-pm-*` leftovers at session start and end; under `pytest-xdist` (`-n`), the global sweep is skipped via `is_running_in_xdist_worker()` so sibling workers never delete each other's active repositories.
- Non-mutating tests reuse `shared_public_repo` (session scope) and description-only `PATCH` tests reuse `shared_patch_repo` (module scope) to minimize `POST /user/repos` calls and avoid GitHub's content-creation secondary rate limit.
- `TC_REPO_POST_006`, `TC_REPO_POST_007` and `TC_REPO_PATCH_007` are marked `@pytest.mark.xfail(strict=True)` because they preserve the Lab 1 expected assertions while documenting known GitHub API discrepancies (`"New repository name must not be blank"`, `"Repository creation failed."`, and `200` on invalid `visibility="secret"`).
