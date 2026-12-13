"""Tells whether the code runs inside a pytest-xdist worker (a process started by `pytest -n`)."""
import os

XDIST_WORKER_ENVIRONMENT_VARIABLE = "PYTEST_XDIST_WORKER"


def is_running_in_xdist_worker():
    return bool(os.environ.get(XDIST_WORKER_ENVIRONMENT_VARIABLE))
