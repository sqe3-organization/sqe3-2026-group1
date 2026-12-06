# API coverage of the automated tests

Lab 6, Activity 1. This document explains how the team measures the coverage of the automated tests
over the GitHub REST API, how to run the measurement, and the results before and after the E2E tests
that were added to improve it.

## 1. Proposed method

Code coverage (lines of code executed) does not apply here: the application under test is the GitHub API
and its code is not ours. The coverage is measured **from the outside**, comparing the requests that the
tests really send with what the API documentation declares. The criteria come from the reference of the
week 6 class material, *Test Coverage Criteria for RESTful Web APIs* (Martin-Lopez, Segura and Ruiz-Cortes, 2019):

| Criterion | One element is... | Covered when at least one request... |
|---|---|---|
| Path | a path template, e.g. `/repos/{owner}/{repo}/labels/{name}` | used that path with any method |
| Operation | a method + path, e.g. `PATCH /gists/{gist_id}` | sent that method to that path |
| Parameter | a documented query or body parameter of an operation | of that operation included the parameter |
| Status class | a documented class (2XX, 3XX, 4XX, 5XX) of an operation | of that operation got a code of that class |
| Status code | a documented status code of an operation | of that operation got exactly that code |

`coverage = covered elements / elements of the catalog x 100`, per criterion, for the whole API and for each module.

**What is the 100 %?** The catalog in [`core/api_catalog.py`](../core/api_catalog.py) lists, for each module of the team,
the operations of its page in the GitHub REST documentation that apply to a personal account, with their documented
status codes and parameters (59 operations, 37 paths). Operations only for organizations, enterprises or GitHub Apps are
out of scope. The class material suggests building this table from the documentation; a reviewed catalog is easier to
discuss than the full OpenAPI description of GitHub (more than 1,000 operations).

**Where do the requests come from?** From the log of the run. With `LOG_LEVEL=DEBUG` the RequestManager writes one line
per request (`POST /repos/o/r/issues -> 201 in 350 ms | auth=token | params=... | request_body=...`). The tool maps each
concrete path to its template (`/gists/public` wins over `/gists/{gist_id}`), reads the names of the parameters and the
status code, and counts. No test had to change and no dependency was added.

Rules that keep the number honest:

- Only documented status codes count. A code that GitHub returns but its documentation does not list (for example a
  401 on an operation whose page does not mention it) is shown in the report as a finding and is not counted.
- Requests outside the catalog (`GET /user`, cleanups of other resources) are listed apart and are not counted.
- Requests sent with a raw `requests.Session` instead of the framework client do not reach the log, so they are not
  counted. This is the case of the older Search tests (`search_client`, `anonymous_client`).
- Some codes cannot be produced on purpose against the real API (`304`, `410`, `503`, `301`/`307` redirects), so
  100 % of status codes is not a realistic target; the operation and status class criteria are the main indicators.

## 2. How to run it

```bash
LOG_LEVEL=DEBUG pytest --ignore=tests/poc --ignore=tests/core   # the API suite, with request lines in the log
python -m core.api_coverage                                     # newest log -> reports/<log>_api_coverage.md
python -m core.api_coverage logs/a.log logs/b.log --output docs/coverage/x.md   # several runs together
```

The tool is covered by offline unit tests in `tests/core/test_api_coverage.py`.

## 3. Results

Both runs used the same command, the same token and the same day (2026-12-06), so the only difference is the
new E2E tests. Full reports: [before](coverage/api-coverage-before.md) and [after](coverage/api-coverage-after.md).

| Criterion | Before | After |
|---|---|---|
| Path | 13/37 (35.1 %) | 37/37 (100 %) |
| Operation | 27/59 (45.8 %) | 59/59 (100 %) |
| Parameter | 52/198 (26.3 %) | 107/198 (54.0 %) |
| Status class | 41/150 (27.3 %) | 82/150 (54.7 %) |
| Status code | 46/207 (22.2 %) | 88/207 (42.5 %) |

| Module | Operations before | Operations after | Status codes before | Status codes after |
|---|---|---|---|---|
| Issues | 6/8 | 8/8 | 15/38 | 17/38 |
| Labels | 5/11 | 11/11 | 8/32 | 18/32 |
| Milestones | 5/5 | 5/5 | 8/10 | 8/10 |
| Gists | 4/15 | 15/15 | 4/58 | 17/58 |
| Repositories | 5/13 | 13/13 | 7/42 | 17/42 |
| Search | 2/7 | 7/7 | 4/27 | 11/27 |

### E2E tests added

| File | Tests | Operations it adds |
|---|---|---|
| `tests/issues/test_e2e_triage.py` | TC_ISS_E2E_003 to 007 | labels of an issue (list, add, replace, remove one, remove all), labels of a milestone, list filters (milestone, labels, creator, assignee, sort), `GET /issues`, `GET /user/issues` |
| `tests/gists/test_gists_e2e.py` | TC_GIST_E2E_001 to 004 | star / check / unstar, starred list, commits, revision by sha, forks, fork own gist (422), gists of a user, public gists with `since` |
| `tests/repositories/test_repositories_e2e_metadata.py` | TC_REPO_E2E_003 to 006 | topics (read and replace), languages, tags, contributors, activity, repositories of a user, all public repositories |
| `tests/search/test_search_e2e_flows.py` | TC_SEARCH_E2E_003 and 004 | users, labels, commits, code and topics search |

### Limitations of this measurement

- The runs used a fine-grained token restricted to the Issues test repository. It cannot create gists or repositories,
  so the tests that need that (the existing Gists and Repositories CRUD tests and the new TC_GIST_E2E_001,
  TC_REPO_E2E_003 and TC_REPO_E2E_005) got 403 in both runs. Some operations are counted through their 403 or 404
  answer; with the classic token of the team (repo, gist, delete_repo) the status code coverage is higher.
- 100 % of operations means every operation of the catalog was exercised at least once, not that it is fully tested:
  parameters (54 %) and status codes (42.5 %) show how much is left.
- Status codes that GitHub returns but its documentation does not list (401 on writes, 404 on label PATCH/DELETE,
  422 on milestone PATCH) appear in the "Other findings" section of each report.
