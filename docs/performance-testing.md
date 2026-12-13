# Performance tests

This document explains if the tools of the framework can run performance tests, which
solution the team proposes, how it is organized, and how to run it.

## 1. Can the current tools run performance tests?

The framework is built with pytest and requests. A performance test needs four things that a functional test does
not: many users at the same time, a load that changes over time (profiles), response-time statistics
(average and percentiles) and a pass/fail rule over those statistics (thresholds).

| Tool | What it gives | What is missing for a performance test |
|---|---|---|
| pytest | Runs tests, fixtures, markers, thresholds as plain `assert` | No virtual users, no load profiles, no percentiles. With pytest-xdist the workers are processes, each one runs one test at a time, so it is parallel execution and not a controlled load |
| requests (`Session`) | One synchronous client with a connection pool | A thread pool would give concurrency, but users, stages and statistics would have to be written and maintained by the team |
| httpx and aiohttp (already in `requirements.txt`) with pytest-asyncio | Asynchronous clients that can send many requests from one process | Same missing pieces as requests |
| pytest-benchmark | Times a function by calling it many times in rounds | It measures how long one call takes, not how the API behaves with many users at once |
| Locust | Virtual users written in Python, load profiles, live statistics, CSV and HTML reports, headless mode, distributed runs | It is another tool, with its own runner. It needs a bridge to pytest to apply thresholds in the same pipeline |

**Decision.** pytest and requests alone cannot run a controlled load, so the framework gets a performance layer
with Locust, which is written in Python like the rest of the framework and reuses its configuration
(`config/settings.py`). pytest stays the runner and the quality gate: it starts Locust, reads its results
and decides if the thresholds were respected. Other options that were studied are Postman (already used for
the load tests manually), Grafana k6 and Artillery, which need JavaScript or YAML files outside the
Python framework.

## 2. Structure

```
performance/locustfile.py        the virtual user, the four read-only requests and the load profile (Locust)
core/performance.py              profiles, thresholds and reader of the Locust results (plain Python)
tests/performance/               the quality gate: pytest runs Locust and checks the thresholds
tests/core/test_performance.py   unit tests of core/performance.py (no token, no Locust)
requirements-performance.txt     Locust, installed only by who runs performance tests
reports/performance/<profile>_<date>/   CSV files and HTML report of every run (ignored by git)
```

Locust runs in its own process. It patches the standard library with gevent when it is imported, and that
would change how pytest and requests work in the same process.

The scenario has the same four requests as `LOAD_01` to `LOAD_04` of the Postman collection (list labels with
100 and with 1 item, get one label, list milestones), so the results of both tools can be compared. They only
read, so a run creates no data and needs no cleanup.

## 3. Load profiles

| Profile | Stages | When to use it |
|---|---|---|
| `smoke` | 1 user for 15 s | Check that the scenario and the credentials work |
| `normal` | 1 user for 10 s (warm-up), then 3 users until 40 s | The usual load. These two profiles are the ones the pytest gate runs |
| `ramp` | 1, 3, 5 and 8 users, one step every 15 s | See where the response time starts to grow |
| `spike` | 2 users, a jump to 10 users for 10 s, back to 2 | See how the API reacts to a sudden burst and recovers |

A profile is a list of stages in `core/performance.py`. To add one, add it to `PROFILES`; the unit tests then
check it against the secondary rate limit of GitHub automatically.

## 4. Thresholds

A run fails when one of these is exceeded (values in `.env`, see `.env.example`):

| Threshold | Default | Variable |
|---|---|---|
| Failed requests (any status 400 or higher, or a timeout) | 0 % | `PERFORMANCE_MAX_FAILURE_RATIO` |
| 95th percentile of the response time | 2000 ms | `PERFORMANCE_MAX_P95_RESPONSE_TIME_MS` |

The 2000 ms are the same limit of the functional tests (`MAX_RESPONSE_TIME_MS`). Requests are never retried
in the load scenario, so a 403 or 429 from the rate limit of GitHub shows up as a failed request.

## 5. How to run it

```bash
pip install -r requirements-performance.txt          # Locust, only needed for performance tests
make test-performance                                 # pytest -m performance: smoke and normal profiles
PERFORMANCE_PROFILE=spike make performance-ui         # Locust web UI on http://localhost:8089
PYTHONPATH=. PERFORMANCE_PROFILE=ramp python -m locust -f performance/locustfile.py --headless
```

A plain `pytest` does not run the performance tests: they send real traffic for up to a minute and are only
selected with `-m performance`. They are also skipped when `GITHUB_TOKEN` is empty, and when the quota of
GitHub is lower than twice the requests the profile can send (the check uses `GET /rate_limit`, which does not
count against the primary limit).

The result of each run is written to the log (`Performance profile normal | 93 requests | 2.33 req/s ...`) and the
files are saved in `reports/performance/`. Open `report.html` to see the charts.

## 6. GitHub limits

The load must stay far below the limits of the API (the functional suite handles them with retries, see
`docs/parallel-execution.md`; the load scenario must not retry): 5,000 requests per hour with a token, and
900 points per minute on a single endpoint (a GET costs 1 point).
With a virtual user waiting at least 0.5 s between requests, the heaviest profile (`spike`, 10 users) sends at most
1,200 requests per minute in total and at most 600 on the busiest endpoint (`/labels`, read by 2 of the 4 requests).
`tests/core/test_performance.py` checks this for every profile. Do not raise the users without checking it.

## 7. Verification and next steps

The structure was verified against a local server that imitates the four endpoints: both profiles pass, a slow
response or a failed request breaks the gate, and the test is skipped without a token, with a low quota or
without `-m performance`. A run against the real API depends on the token and the quota of each person.

Next steps, in order:
1. Run `make test-performance` against the real API and keep the first results as the baseline.
2. Run the gate in the CI pipeline on demand, not on every change, because it consumes quota.
3. Add scenarios that write (create, update and delete), with data of its own per virtual user so they do not
   collide, and keep them below 80 content-creating requests per minute.
4. Run Locust distributed (`--master` and `--worker`) if one machine cannot generate the load.
5. Keep the reports of every run to follow the trend of the response times.
