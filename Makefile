PYTHON ?= $(shell [ -x .venv/bin/python ] && echo .venv/bin/python || echo python3)

.PHONY: test test-parallel test-unit test-performance performance-ui

test:
	$(PYTHON) -m pytest

# test:parallel - authenticated API suite, 2 workers grouped by module (see docs/parallel-execution.md)
test-parallel:
	bash scripts/test_parallel.sh $(ARGS)

test-unit:
	$(PYTHON) -m pytest tests/core -n 4

test-performance:
	$(PYTHON) -m pytest -m performance tests/performance

performance-ui:
	PYTHONPATH=. $(PYTHON) -m locust -f performance/locustfile.py
