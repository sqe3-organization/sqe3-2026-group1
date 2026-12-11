# Parallel Test Execution & Real-Run Analysis

This document evaluates parallel test execution in this framework using `pytest-xdist`, compares real sequential and parallel runs against the live GitHub REST API, documents every collision and bottleneck found, and provides a per-team status summary with concrete improvement suggestions derived from real runs.

A real Markdown report generated automatically at the end of a parallel run (`LOG_LEVEL=DEBUG`, `-n 2 --dist loadscope`) is committed at [docs/samples/sample-parallel-test-run-report.md](samples/sample-parallel-test-run-report.md) (because `reports/` is git-ignored).

---

## 1. Feasibility Assessment

Parallel execution is **feasible** with `pytest-xdist` (`pytest-xdist==3.8.0`, added to `requirements.txt`), because pytest runs each worker in an isolated OS process (`gw0`, `gw1`, ...). Several parts of the framework were already designed with multi-process execution in mind, while others require constraints or fixes:

| Component | Parallel Compatibility | Notes |
| --- | --- | --- |
| `core/request_manager.py` | Safe | Process-local Singleton (`requests.Session` per worker, double-checked locking with `threading.Lock`). |
| `core/data_factory.py` | Safe | Uses UUID suffixes (`qa-pm-<tc>-<hex6>`) and Faker so resource names do not collide across workers. |
| `core/logger.py` | Safe | Shares `TEST_RUN_ID` via environment variable so all workers append to one run log, tagging each line with `PYTEST_XDIST_WORKER` (`gw0`, `gw1`, `main`). |
| `tests/conftest.py` | **Fixed in this branch** | `pytest_sessionfinish` already skipped report generation in workers, **but** `pytest_runtest_logstart` and `pytest_runtest_logreport` fired in both the worker and the controller, double-counting every test in the report (e.g. `274` instead of `137`). Fixed via `_is_xdist_controller` in `pytest_configure`. |
| Session `autouse` leftover cleanups | **Fixed across all areas** | `repositories`, `gists`, `labels`, and `milestones` all guard their `scope="session", autouse=True` sweeps via `is_running_in_xdist_worker()` (`core/xdist_worker.py`), covered by `tests/core/test_session_cleanup_guard.py`. |
| GitHub REST API rate limits | **Constrained** | Primary limit is 5,000 req/h (authenticated), **but** anonymous calls are capped at **60 req/h per IP** and content creation (`POST /user/repos`) enforces a strict **secondary rate limit** (`HTTP 403`) that triggers faster under concurrency. |

### Distribution Modes Evaluated

- `--dist load` (default): distributes individual tests dynamically across workers. Fastest wall-clock time, **highest collision risk** because tests from the same module (sharing module-scoped fixtures like `read_only_milestones`) split across workers.
- `--dist loadscope` (recommended): groups tests by module/class onto a single worker. Preserves module-scoped fixtures and eliminates intra-module races while still parallelizing across modules.
- `--dist loadfile`: groups by file (equivalent to `loadscope` for function-based test modules).

---

## 2. How to Run Tests in Parallel

Install dependencies (including `pytest-xdist==3.8.0`):

```bash
pip install -r requirements.txt
```

### `test:parallel` script

```bash
make test-parallel                         # 2 workers, --dist loadscope, API suite only
make test-parallel ARGS="-m smoke"         # extra pytest arguments
scripts/test_parallel.sh -n 4              # same thing without make
```

### Parallel Resilience Mitigations

- **Unified xdist guard across all areas:** `repositories`, `labels`, `milestones`, and `gists` skip their session-wide `qa-pm-*` sweeps inside xdist workers via `is_running_in_xdist_worker()` (`core/xdist_worker.py`), leaving cleanup to per-test fixtures.
- **Differentiated write latency threshold:** `assert_common()` keeps `MAX_RESPONSE_TIME_MS` (2000 ms) for reads and uses `MAX_WRITE_RESPONSE_TIME_MS` (5000 ms) for write methods (`POST`, `PUT`, `PATCH`, `DELETE`).
- **Automatic rate-limit retries:** `RequestManager.send()` detects `HTTP 429` and `HTTP 403` secondary rate limits, waits for `Retry-After` (or `RATE_LIMIT_DEFAULT_WAIT_SECONDS`, capped at `RATE_LIMIT_MAX_WAIT_SECONDS`), and retries up to `RATE_LIMIT_MAX_RETRIES` times while logging a `WARNING` per retry.
- **Lower `POST /user/repos` pressure:** non-destructive `PATCH` tests reuse `shared_patch_repo` (module scope) and `shared_public_repo` (session scope), and `test_tc_repo_post_004` is marked `@pytest.mark.no_token`.

Recommended commands:

```bash
# Unit tests (fully isolated, no GitHub API calls)
pytest tests/core -n 4

# Authenticated API suite in parallel (recommended: 2 workers, grouped by module)
pytest -n 2 --dist loadscope --ignore=tests/poc --ignore=tests/core -m "not no_token"

# With DEBUG logging so the automatic report includes the "Slowest requests" table
LOG_LEVEL=DEBUG pytest -n 2 --dist loadscope --ignore=tests/poc --ignore=tests/core -m "not no_token"

# Single area in parallel
pytest tests/milestones -n 2 --dist loadscope
```

> **Note:** Keep worker count conservative (`-n 2`) for live GitHub API runs. Higher counts (`-n 4` or `-n auto`) increase latency spikes and accelerate GitHub's secondary rate limit on `POST /user/repos`.

---

## 3. Real Execution Benchmarks

All live API comparisons below ran against `https://api.github.com` on the exact same 137 authenticated API tests (`--ignore=tests/poc --ignore=tests/core -m "not no_token"`, excluding `poc` and `no_token` tests to isolate parallelism from the 60 req/h unauthenticated IP cap).

### 3.1 Unit Tests (`tests/core` — 236 tests, offline)

| Run Mode | Command | Duration | Passed | Reported Total | Notes |
| --- | --- | --- | --- | --- | --- |
| Sequential | `pytest tests/core` | 0.54 s | 236/236 | 236 | Fastest for tiny offline unit tests (no worker spawn overhead). |
| Parallel (before fix) | `pytest tests/core -n 4` | 1.71 s | 230/230 | **460 (bug)** | Every test logged twice (`gwX` + `main`). |
| Parallel (after resilience fixes) | `pytest tests/core -n 4` | 2.26 s | 376/376 | **376 (fixed)** | Exact count across `gw0`–`gw3` including xdist guard, latency, and rate-limit retry unit tests. |

### 3.2 Live GitHub API Suite (137 authenticated tests)

| Run Mode | Command | Wall Time | Speedup | Passed | Failed | Errors | Reported Total | Cross-Worker Collisions |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Sequential baseline | `pytest --ignore=tests/poc --ignore=tests/core -m "not no_token"` | **209.10 s** (3m 29s) | 1.00x | 115 | 11 | 11 | 137 | 0 |
| Parallel (before fixes) | `pytest -n 4` (`--dist load`) | **76.05 s** (1m 16s) | **2.75x** (-63.6%) | 117 | 16 | 4 | **274 (bug)** | **5** (`labels`, `milestones`, `repositories`) + 3 latency spikes |
| Parallel (after fixes) | `LOG_LEVEL=DEBUG pytest -n 2 --dist loadscope` | **115.21 s** (1m 55s) | **1.81x** (-44.9%) | 114 | 12 | 11 | **137 (fixed)** | **0** |
| Parallel (after resilience fixes, 172 tests) | `LOG_LEVEL=DEBUG make test-parallel` | **475.99 s*** (7m 56s) | — | **155** (90.1%) | 14 | **3** | **172** | **0** |

*\*Includes 3 × 20 s rate-limit retry backoffs on `POST /user/repos`; all 24/24 smoke tests passed with 0 latency failures and 0 framework errors.*

> A full unfiltered sequential run of all 421 collected tests (`pytest`) was also executed (345.84 s / 5m 45s: 370 passed, 49 failed, 2 errors). Nearly all extra failures in that run were `HTTP 403` from exhausting GitHub's 60 req/h unauthenticated IP quota across `tests/poc/*`, `*_auth.py`, and `no_token` tests.

---

## 4. Difficulties, Collisions, and Bottlenecks Observed

Running the live suite in parallel surfaced seven concrete problems backed by real logs and tracebacks:

### 4.1 Cross-Worker Session Cleanup Collisions (Data Collision)
Four area `conftest.py` files (`repositories`, `gists`, `labels`, `milestones`) declare `scope="session", autouse=True` fixtures that sweep and delete all `qa-pm-*` resources at setup and teardown. Under `pytest-xdist`, each worker executes its own session lifecycle independently. In the `-n 4 --dist load` run, sibling workers actively deleted each other's live test data mid-test:
- **Labels:** `test_tc_label_patch_001` (`gw0`) patched `qa-pm-label-patch-001-78cc90` (`200 OK`), then immediately received `404 Not Found` (`KeyError: 'name'`) on the follow-up `GET` because another worker's `remove_leftover_test_labels_before_and_after_session` deleted the label.
- **Milestones:** `test_tc_milestone_get_007` and `test_tc_milestone_get_008` (`gw3`) failed (`AssertionError: assert {'qa-pm-milestone-open-2-...'} <= set()`) because another worker swept the repository's milestones while `gw3` was paginating over `read_only_milestones`.
- **Repositories:** `test_tc_repo_delete_001` (`gw1`) created `qa-pm-repo-delete-030ff3` in setup, then got `HTTP 404` instead of `204` on `DELETE` because another worker's `leftovers_cleanup` deleted it first. `gw0` also logged a framework error: `Could not delete the leftover repository qa-pm-repo-e2e-001-1fae6d | status=404`.

**Fix applied across all areas (`tests/repositories/conftest.py`, `tests/labels/conftest.py`, `tests/milestones/conftest.py`, `tests/gists/conftest.py`):** all four session `autouse` sweeps now use `is_running_in_xdist_worker()` (`core/xdist_worker.py`) to skip the global prefix sweep inside xdist workers while keeping full pre/post sweeps in sequential runs. All four are covered by `tests/core/test_session_cleanup_guard.py`.

### 4.2 Duplicate Log Entries and Double-Counted Report Totals (Framework Bug)
Under `pytest-xdist`, `pytest_runtest_logstart` and `pytest_runtest_logreport` execute both inside the worker (`gw0`–`gw3`) and again in the controller (`main`) when the serialized `TestReport` is received. Before our fix, every test produced two `RESULT` lines, causing the Markdown report to report **460/230** (`tests/core`) and **274/137** (API suite) and duplicating every entry in `## Failures`.

**Fix applied (`tests/conftest.py`):** added `pytest_configure(config)` to detect the xdist controller (`bool(config.option.numprocesses) and not os.environ.get("PYTEST_XDIST_WORKER")`) and return early in `pytest_runtest_logstart` and `pytest_runtest_logreport` on the controller. Covered with unit tests in `tests/core/test_conftest_report.py`.

### 4.3 GitHub Secondary Rate Limit on Repository Creation (`HTTP 403`)
Even with `4,499 / 5,000` primary API requests remaining, repeated `POST /user/repos` calls triggered GitHub's content-creation secondary rate limit:
```text
HTTP/2 403 — "You have exceeded a secondary rate limit and have been temporarily blocked from content creation."
```
This caused all 18–19 failures/errors in `tests/repositories/` during back-to-back runs. Parallelizing repository creation compounds this because multiple workers send `POST /user/repos` concurrently despite the per-worker `REPO_PAUSE_SECONDS` sleep.

### 4.4 Unauthenticated IP Rate Limit (`60 req/hour`)
Anonymous requests (`no_token`, `tests/poc/*`, and unauthenticated negative tests like `test_tc_repo_post_004`) share a **60 requests/hour per IP** bucket. A single full run including `tests/poc/` exhausts this quota and causes cascading `HTTP 403` failures across modules. Notably, `test_tc_repo_post_004` sends an unauthenticated request without carrying `@pytest.mark.no_token`.

### 4.5 Response-Time SLA Breaches Under Concurrency (`MAX_RESPONSE_TIME_MS = 2000`)
In the `-n 4` run, concurrent repository creation pushed GitHub response latency to **3,923–4,053 ms**, causing `test_tc_repo_e2e_001`, `test_tc_repo_e2e_002`, and `test_tc_repo_post_001` to fail `assert_common()`'s strict `2000 ms` threshold even though the requests succeeded (`201 Created`).

### 4.6 Shared Mutable Repository State (`OWNER/REPO`)
Issues, Labels, and Milestones all operate against the same target repository (`OWNER/REPO`). Any test asserting exact collection sizes or pagination boundaries (e.g. `test_tc_label_get_004`, `test_tc_milestone_get_007`) is sensitive to concurrent writes from other workers and to pre-existing repository state (`MINIMUM_LABELS_IN_TEST_REPOSITORY = 12` failed because the test repository had `10` labels).

### 4.7 Cross-Module Token Scope Conflict
`tests/issues/test_e2e.py::test_tc_iss_e2e_002` assumes `GITHUB_TOKEN` is a fine-grained PAT restricted to `OWNER/REPO` and expects `POST /repos/octocat/Hello-World/issues` to return `403` or `404`. However, running the full suite requires a classic PAT with `repo`, `gist`, and `delete_repo` scopes (needed by Repositories and Gists), which is permitted to open issues on public repositories and therefore receives `201`.

---

## 5. Per-Team Status & Improvement Suggestions (Derived from Real Runs)

The table below reflects real execution results from the sequential baseline (`test_run_20261205_021835.log`), the initial `-n 4 --dist load` parallel run (`test_run_20261205_022925.log`), the verified `-n 2 --dist loadscope` run (`test_run_20261205_023644.log`), and the latest `LOG_LEVEL=DEBUG make test-parallel` run after resilience fixes (`test_run_20261211_004336.log`, committed in [docs/samples/sample-parallel-test-run-report.md](samples/sample-parallel-test-run-report.md)).

| Team / Area | Tests (latest) | Parallel `-n 2` (before resilience) | Parallel `make test-parallel` (latest) | Current Status |
| --- | --- | --- | --- | --- |
| **Core (unit)** | 376 (offline) | 236P / 0F / 0E | **376P / 0F / 0E** | **Healthy.** 100% pass sequentially and with `-n 4`. |
| **Gists** | 35 | 22P / 0F / 0E | **35P / 0F / 0E** | **Healthy.** Session cleanup guarded with `is_running_in_xdist_worker()`. |
| **Milestones** | 33 | 27P / 0F / 0E | **32P / 1F / 0E** | **Healthy.** Session cleanup guarded; single failure (`perm_001`) was anonymous 60 req/h IP quota. |
| **Search** | 22 | 20P / 0F / 0E | **22P / 0F / 0E** | **Healthy.** 100% pass. |
| **Issues** | 29 | 22P / 2F / 0E | **27P / 2F / 0E** | **2 persistent failures** (1 known API defect + 1 token scope conflict). |
| **Labels** | 24 | 16P / 2F / 0E | **21P / 3F / 0E** | **Session cleanup guarded**; 2 persistent failures + 1 anonymous IP quota (`perm_001`). |
| **Repositories** | 29 | 7P / 8F / 11E | **18P / 8F / 3E** | **Improved from 11E to 3E**; 0 latency failures, 24/24 smoke pass, remaining 3E/3F from sustained `POST /user/repos` secondary rate limit. |

*\*The pre-fix `-n 4` unit run executed 230 tests before the 6 new unit tests in this branch were added.*

### Actionable Improvement Suggestions by Team

1. **Repositories Team:**
   - **Reduce repository creations per run:** consolidate read/patch/negative tests onto fewer shared session-scoped test repositories (instead of creating a fresh repo in every `patch_repo` / `delete_target_repo` test) and add retry-with-backoff or `Retry-After` handling for `HTTP 403` secondary rate limits.
   - **Tag unauthenticated tests consistently:** add `@pytest.mark.no_token` to `test_tc_repo_post_004` (sends an anonymous request) so anonymous-quota filtering works cleanly.
   - **Relax latency threshold for repo creation:** `POST /user/repos` legitimately takes `2–4 s` under concurrent load; consider a higher SLA constant for write-heavy endpoints than `MAX_RESPONSE_TIME_MS = 2000`.

2. **Issues Team:**
   - **Decouple token scope in `test_tc_iss_e2e_002`:** use a dedicated fine-grained token env var (e.g. `TOKEN_SCOPED_ISSUES` or `TOKEN_NO_ADMIN`) instead of assuming `GITHUB_TOKEN` is restricted to one repository, so the test passes when the full multi-module suite runs together.
   - **Mark known GitHub defect explicitly:** consider `@pytest.mark.xfail(strict=True, reason="Known GitHub API defect: returns 200 for invalid state")` on `test_tc_iss_patch_006` so CI distinguishes known upstream defects from regressions.

3. **Labels Team:**
   - **Guard session leftover cleanup for xdist (done):** `remove_leftover_test_labels_before_and_after_session` skips the sweep inside xdist workers, which prevents the cross-worker `404` deletions (`test_tc_label_patch_001`).
   - **Remove hardcoded repo assumption in `test_tc_label_get_004`:** instead of asserting `len(labels) >= 12` (which breaks on freshly created test repos with 9–10 labels), seed temporary labels or assert `>= 1` and verify all created labels appear on a single page.
   - **Mark known GitHub defect:** consider `@pytest.mark.xfail` on `test_tc_label_post_002` (missing `color` returns `201`).

4. **Milestones Team:**
   - **Guard session leftover cleanup for xdist (done):** `remove_leftover_test_milestones_before_and_after_session` skips the sweep inside xdist workers, so workers cannot wipe `read_only_milestones` created by sibling workers (`test_tc_milestone_get_007`, `008`).

5. **Gists Team:**
   - **Guard session leftover cleanup for xdist (done):** `remove_leftover_test_gists_before_and_after_session` now skips the sweep inside xdist workers via `is_running_in_xdist_worker()`.

6. **Search Team:**
   - **Migrate to `RequestManager` / `GitHubClient`:** `tests/search/conftest.py` creates standalone `requests.Session()` instances (`search_client`, `anonymous_client`), bypassing `RequestManager`. As a result, none of Search's HTTP calls appear in the framework log or in the report's `Slowest requests` table (0 of 293 logged requests came from Search).
   - **Clean up duplicated files and hooks:** `tests/search/conftest.py` has a duplicated module docstring and a duplicate `pytest_collection_modifyitems` hook (already handled in `tests/conftest.py`), and both `test_search_repos.py` and `test_search_repositories.py` exist in the folder.

7. **Framework / CI-Wide Improvements:**
   - **Isolate `tests/poc/` from default runs:** configure `norecursedirs` or a `poc` marker so default `pytest` runs do not burn the 60 req/h anonymous IP quota on exploratory proof-of-concept scripts.
   - **Configure `asyncio_default_fixture_loop_scope = function` in `pytest.ini`** to eliminate the repeated `pytest-asyncio` deprecation warning printed by every xdist worker.
   - **Run parallel CI with `--dist loadscope -n 2` (or per-area `xdist_group`):** run unit tests (`tests/core`) on every PR, smoke tests (`-m smoke`) in parallel with 2 workers, and isolate write-heavy `repositories` tests into their own sequential job to avoid triggering GitHub's secondary rate limit.
