"""API coverage of the automated tests, measured from the requests they really sent.

Method: black-box coverage criteria for RESTful APIs (Martin-Lopez, Segura and Ruiz-Cortes,
"Test Coverage Criteria for RESTful Web APIs", 2019), the reference of the class material of week 6.
The application is described by the catalog of core/api_catalog.py and each criterion is the
percentage of its elements that at least one request of the test run exercised:

    input criteria    path        every path template of the catalog
                      operation   every method + path pair
                      parameter   every documented query/body parameter of every operation
    output criteria   status class  every documented class (2XX, 3XX, 4XX, 5XX) of every operation
                      status code   every documented status code of every operation

The requests come from the log of a run made with LOG_LEVEL=DEBUG: the RequestManager writes one
line per request ("GET /path -> 200 in 120 ms | auth=... | params=... | request_body=..."),
so the metric needs no change in the tests and no extra dependency.

    LOG_LEVEL=DEBUG pytest --ignore=tests/poc --ignore=tests/core
    python -m core.api_coverage                       # newest log of LOG_DIRECTORY
    python -m core.api_coverage logs/a.log logs/b.log # several runs together

The Markdown report is printed and saved in reports/ (or in the file given with --output).
"""
import argparse
import ast
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from config import settings
from core.api_catalog import CATALOG, MODULES
from core.log_report import find_newest_log_file, parse_log_line

REPORTS_DIRECTORY = "reports"
CRITERIA = ("path", "operation", "parameter", "status class", "status code")

REQUEST_LINE_PATTERN = re.compile(
    r"^(?P<method>[A-Z]+) (?P<url>\S+) -> (?P<status_code>\d+) in \d+ ms"
    r"(?: \| auth=\S+ \| params=(?P<params>.*?) \| request_body=(?P<body>.*?) \| response_body=)?"
)
DICTIONARY_KEY_PATTERN = re.compile(r"'([A-Za-z_][A-Za-z0-9_]*)':")
PATH_PARAMETER_PATTERN = re.compile(r"\{[^/{}]+\}")


@dataclass(frozen=True)
class ObservedRequest:
    """One request read from the log: what the coverage needs of it."""

    method: str
    path: str
    status_code: int
    parameter_names: frozenset = frozenset()


def top_level_keys(logged_value):
    """Names of the keys of a dict written with repr() in the log ("None" when nothing was sent).

    The log cuts long bodies, so when the text is not a complete dict the keys are found with a regex.
    """
    if not logged_value or logged_value == "None":
        return set()
    try:
        value = ast.literal_eval(logged_value)
    except (ValueError, SyntaxError):
        return set(DICTIONARY_KEY_PATTERN.findall(logged_value))
    return set(value) if isinstance(value, dict) else set()


def parse_request_line(message):
    """Returns the ObservedRequest of a request line of the RequestManager, or None."""
    match = REQUEST_LINE_PATTERN.match(message)
    if match is None:
        return None
    url = urlsplit(match["url"])
    names = {name for name, _ in parse_qsl(url.query)}
    names |= top_level_keys(match["params"])
    names |= top_level_keys(match["body"])
    return ObservedRequest(match["method"], url.path, int(match["status_code"]), frozenset(names))


def read_observed_requests(log_file_paths):
    requests = []
    for log_file_path in log_file_paths:
        with open(log_file_path, encoding="utf-8") as log_file:
            for line in log_file:
                entry = parse_log_line(line)
                observed = parse_request_line(entry.message) if entry else None
                if observed is not None:
                    requests.append(observed)
    return requests


def template_pattern(path_template):
    """/repos/{owner}/{repo} -> ^/repos/[^/]+/[^/]+$"""
    literal_parts = PATH_PARAMETER_PATTERN.split(path_template)
    return re.compile("^" + "[^/]+".join(re.escape(part) for part in literal_parts) + "/?$")


class OperationMatcher:
    """Finds the catalog operation of a concrete request. When several templates match
    (/gists/public and /gists/{gist_id}), the one with fewer path parameters wins."""

    def __init__(self, operations):
        ordered = sorted(operations, key=lambda operation: len(PATH_PARAMETER_PATTERN.findall(operation.path)))
        self._patterns = [(operation, template_pattern(operation.path)) for operation in ordered]

    def find(self, method, path):
        for operation, pattern in self._patterns:
            if operation.method == method and pattern.match(path):
                return operation
        return None


def status_class(status_code):
    return f"{status_code // 100}XX"


@dataclass
class CoverageResult:
    """Covered and total elements of each criterion, for the whole catalog and for each module."""

    covered: dict = field(default_factory=lambda: defaultdict(set))    # criterion -> covered elements
    elements: dict = field(default_factory=lambda: defaultdict(set))   # criterion -> all elements
    by_module: dict = field(default_factory=dict)                      # module -> CoverageResult
    observed_statuses: dict = field(default_factory=lambda: defaultdict(set))  # operation key -> codes
    undocumented_statuses: dict = field(default_factory=lambda: defaultdict(set))
    requests_out_of_catalog: dict = field(default_factory=lambda: defaultdict(int))
    request_count: int = 0

    def percentage(self, criterion):
        total = len(self.elements[criterion])
        return 100 * len(self.covered[criterion]) / total if total else 0.0

    def counts(self, criterion):
        return len(self.covered[criterion]), len(self.elements[criterion])


def catalog_elements(operation):
    """criterion -> elements that one operation adds to the 100 %."""
    return {
        "path": {operation.path},
        "operation": {operation.key},
        "parameter": {(operation.key, name) for name in operation.parameters},
        "status class": {(operation.key, status_class(code)) for code in operation.statuses},
        "status code": {(operation.key, code) for code in operation.statuses},
    }


def covered_elements(operation, request):
    """criterion -> elements of the operation that one request exercised (only documented ones)."""
    documented = catalog_elements(operation)
    exercised = {
        "path": {operation.path},
        "operation": {operation.key},
        "parameter": {(operation.key, name) for name in request.parameter_names},
        "status class": {(operation.key, status_class(request.status_code))},
        "status code": {(operation.key, request.status_code)},
    }
    return {criterion: exercised[criterion] & documented[criterion] for criterion in CRITERIA}


def measure_coverage(requests, operations=CATALOG):
    total = CoverageResult()
    total.by_module = {module: CoverageResult() for module in sorted({op.module for op in operations})}
    for operation in operations:
        for criterion, elements in catalog_elements(operation).items():
            total.elements[criterion] |= elements
            total.by_module[operation.module].elements[criterion] |= elements

    matcher = OperationMatcher(operations)
    for request in requests:
        total.request_count += 1
        operation = matcher.find(request.method, request.path)
        if operation is None:
            total.requests_out_of_catalog[f"{request.method} {request.path}"] += 1
            continue
        total.observed_statuses[operation.key].add(request.status_code)
        if request.status_code not in operation.statuses:
            total.undocumented_statuses[operation.key].add(request.status_code)
        for criterion, elements in covered_elements(operation, request).items():
            total.covered[criterion] |= elements
            total.by_module[operation.module].covered[criterion] |= elements
    return total


# ------------------------------------------------------------------------------------ report
def render_table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]
    return "\n".join(lines)


def format_criterion(result, criterion):
    covered, total = result.counts(criterion)
    return f"{covered}/{total} ({result.percentage(criterion):.1f} %)"


def render_summary(result):
    rows = [[criterion, *result.counts(criterion), f"{result.percentage(criterion):.1f} %"] for criterion in CRITERIA]
    return "## Coverage by criterion\n\n" + render_table(["Criterion", "Covered", "Total", "Coverage"], rows)


def module_order(name):
    return MODULES.index(name) if name in MODULES else len(MODULES)


def render_modules(result):
    rows = [[module, *(format_criterion(result.by_module[module], criterion) for criterion in CRITERIA)]
            for module in sorted(result.by_module, key=module_order)]
    return "## Coverage by module\n\n" + render_table(["Module", *CRITERIA], rows)


def render_operations(result, operations=CATALOG):
    rows = []
    for operation in operations:
        observed = sorted(result.observed_statuses.get(operation.key, ()))
        missing_codes = [code for code in operation.statuses if code not in observed]
        covered_parameters, total_parameters = (
            len([e for e in result.covered["parameter"] if e[0] == operation.key]), len(operation.parameters))
        rows.append([
            operation.module,
            f"`{operation.key}`",
            "yes" if observed else "**no**",
            ", ".join(map(str, observed)) or "-",
            ", ".join(map(str, missing_codes)) or "-",
            f"{covered_parameters}/{total_parameters}" if total_parameters else "-",
        ])
    header = ["Module", "Operation", "Covered", "Status codes seen", "Documented codes not seen", "Parameters"]
    return "## Operations of the catalog\n\n" + render_table(header, rows)


def render_extra_findings(result):
    lines = ["## Other findings"]
    if result.undocumented_statuses:
        rows = [
            [f"`{key}`", ", ".join(map(str, sorted(codes)))]
            for key, codes in sorted(result.undocumented_statuses.items())
        ]
        lines.append("Status codes returned by GitHub that the documentation of the operation does not list "
                     "(they are not counted in the metric):\n\n" + render_table(["Operation", "Codes"], rows))
    if result.requests_out_of_catalog:
        rows = [[f"`{key}`", count] for key, count in sorted(result.requests_out_of_catalog.items())]
        lines.append("Requests to endpoints outside the catalog (preconditions and helpers):\n\n"
                     + render_table(["Request", "Times"], rows))
    return "\n\n".join(lines)


def render_report(result, log_file_names):
    header = ("# API coverage report\n\n"
              f"Logs: {', '.join(f'`{name}`' for name in log_file_names)}  \n"
              f"Requests read: {result.request_count}  \n"
              "Method: Test Coverage Criteria for RESTful Web APIs (catalog in `core/api_catalog.py`).")
    sections = [header, render_summary(result), render_modules(result), render_operations(result),
                render_extra_findings(result)]
    return "\n\n".join(sections) + "\n"


def main(arguments=None):
    parser = argparse.ArgumentParser(description="API coverage of a test run, read from its DEBUG log.")
    parser.add_argument("log_files", nargs="*", help="log files to read (default: the newest one of LOG_DIRECTORY)")
    parser.add_argument("--output", help="Markdown file to write (default: reports/<log name>_api_coverage.md)")
    given = parser.parse_args(arguments)

    log_files = [Path(name) for name in given.log_files] or [find_newest_log_file(settings.LOG_DIRECTORY)]
    if not all(path is not None and path.is_file() for path in log_files):
        print(f"No log file found. Run the tests with LOG_LEVEL=DEBUG first (logs go to '{settings.LOG_DIRECTORY}').")
        return 1

    result = measure_coverage(read_observed_requests(log_files))
    if result.request_count == 0:
        print("The log has no request lines: run the tests with LOG_LEVEL=DEBUG.")
        return 1
    report_text = render_report(result, [path.name for path in log_files])
    default_output = Path(REPORTS_DIRECTORY) / f"{log_files[-1].stem}_api_coverage.md"
    output = Path(given.output) if given.output else default_output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(report_text, encoding="utf-8")
    print(report_text)
    print(f"Report saved in {output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
