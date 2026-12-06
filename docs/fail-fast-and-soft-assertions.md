# Fail-fast and soft assertions

Two ways od deciding ghow much of a run is lost when something fails. Fail-fast stops the **run** at the first failed test. Soft assertions keep a **test** going after a failed check, so one run reports every difference instead of only the first one.

Both are possible in Python with pytest. Fail-fast is built in; soft assertions need the `pytest-check` plugin (`requirements.text`).

# 1. Fail-fast

### Is it feasible?

Yes, without any extra dependency. pytest stops the run after N failed tests:

| Option | Effect |
|---|---|
| `-x` (`--exitfirst`) | stops after the first failed test |
| `--maxfail=N` | stops after N failed tests |

The tests that were not executed are not reported as skipped or failed: they are simply not run.
The summary line says `stopping after N failures`

### Commands

```bash
pytest -m smoke -x # stop at the first failed smoke test
pytest -m regression --maxfail=5 # stop after five failed tests
pytest tests/labels -x # stop at the first failure of one area
```

### Behaviour measured on this framework

| Situation | Result |
|---|---|
| Sequential, no option | every test runs: `2 failed, 2 passed` |
| Sequential, `-x` | `stopping after 1 failures`: `1 failed, 1 passed` |
| Sequential, `--maxfail=2` | stops after the second failure: `2 failed, 1 passed` |
| A test with soft failures, `-x` | the test counts as one failed test and stops the run |
| `-n 2 -x` (pytest-xdist) | the run is interrupted (`xdist.dsession.Interrupted`), but the tests already running in other workers finish |

With `-n`, the tests are split between workers, so the number of tests that run after the first
failure changes from run to run. Use fail-fast without `-n` when a reproducible stop point matters.

### Decision

Fail-fast is **opt-in**. `pytest.ini` is not changed: a normal run still reports every failing test,
which is what the regression stage needs. Fail-fast is meant for the smoke stage: if the main happy path
of an endpoint fails (for example, the token is wrong), running the other tests only repeats the same error.

## 2. Soft assertions

### Is it feasible?

Yes. A plain `assert` raises on the first failure, so the rest of the test is never executed.
`pytest-check` records the failure and continues; when the test body ends, the test is failed and
**all** the recorded failures are reported together. It is the equivalent of `expect.soft` in Vitest.

```python
from pytest_check import check

check.equal(actual_label["name"], expected_label["name"], "label name")
check.equal(actual_label["color"], expected_label["color"], "label color")
```

Available checks used here: `check.equal`, `check.less`, `check.is_in`, `check.is_not_in`,
`check.is_true` and `check.is_`.

### Where they are used

A soft check only makes sense when the checks are **independent**. They are used in the shared
helpers that verify several separate things about the same response:

| Helper | Soft checks |
|---|---|
| `assert_common` (`core/assertions.py`) | response time, `Content-Type`, `X-GitHub-Request-Id` header |
| `assert_label_matches` (`core/label_assertions.py`) | name, description, color |
| `assert_gist_matches_post_payload` and `assert_gist_matches_patch_payload` (`core/gist_assertions.py`) | description, visibility, files and content |

They stay as hard `assert`s when a later step depends on the earlier one. Reading the `message` of an
error is meaningless if the status code is wrong, and validating a schema on a wrong response only adds
noise. For that reason `assert response.status_code == ...` and `assert_schema` are not soft.

### Example

A response that is slow, is `text/html` and has no request id now reports three failures in one run:

```text
FAILURE: check 2500.0 < 2000: response took 2500 ms
FAILURE: check application/json in text/html: Content-Type is 'text/html', not JSON
FAILURE: check X-GitHub-Request-Id in {'Content-Type': 'text/html'}: X-GitHub-Request-Id header is missing
Failed Checks: 3
```

With plain `assert`, only the first line would have appeared.

### Testing the helpers

A soft helper does not raise, so `pytest.raises(AssertionError)` cannot check it. The unit tests use the
`take_soft_failures` fixture (`tests/core/conftest.py`): it returns the failures recorded so far and
clears them, so the unit test can assert on them without failing itself.

### Limitation

The log and the execution report (`core/run_logging.py`) keep only the first line of the failure
message, so for a test with several soft failures they show the first failed check. The complete list
is in the console output of pytest and in the pytest-html report.

### Decision

Soft assertions are added to the shared helpers only, so the 145 existing tests benefit without being edited.
`pytest-check` is in `requirements.txt` and not in `requirements-dev.txt` because `core/` imports it at run time.
