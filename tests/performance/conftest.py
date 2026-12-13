import pytest

from config import settings

PERFORMANCE_MARKER = "performance"
SKIP_REASON_NOT_SELECTED = "performance test: run it with pytest -m performance"
SKIP_REASON_WITHOUT_TOKEN = "GITHUB_TOKEN is empty in .env"


def pytest_collection_modifyitems(config, items):
    performance_tests_are_selected = PERFORMANCE_MARKER in (config.getoption("markexpr") or "")
    for item in items:
        if item.get_closest_marker(PERFORMANCE_MARKER) is None:
            continue
        if not performance_tests_are_selected:
            item.add_marker(pytest.mark.skip(reason=SKIP_REASON_NOT_SELECTED))
        elif not settings.TOKEN:
            item.add_marker(pytest.mark.skip(reason=SKIP_REASON_WITHOUT_TOKEN))
