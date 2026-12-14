"""Values of the Postman environment "GitHub Issues - SQE3", now read from .env."""
import os
from urllib.parse import quote

from dotenv import load_dotenv

load_dotenv()

BASE_URL = os.getenv("API_BASE_URL", "https://api.github.com")
API_VERSION = os.getenv("API_VERSION", "2026-03-10")
TOKEN = os.getenv("GITHUB_TOKEN", "")
OWNER = os.getenv("OWNER", "lucasgabrieldls")
REPO = os.getenv("REPO", "sqe3-issues-test")
PUBLIC_OWNER = os.getenv("PUBLIC_OWNER", "octocat")
PUBLIC_REPO = os.getenv("PUBLIC_REPO", "Hello-World")
MAX_RESPONSE_TIME_MS = int(os.getenv("MAX_RESPONSE_TIME_MS", "2000"))
# Write requests (POST/PUT/PATCH/DELETE) create or change data on GitHub and are legitimately slower,
# especially in parallel runs, so they get their own higher threshold.
MAX_WRITE_RESPONSE_TIME_MS = int(os.getenv("MAX_WRITE_RESPONSE_TIME_MS", "5000"))
# Retries when GitHub rejects a request with a rate limit (HTTP 429 or 403 secondary rate limit)
RATE_LIMIT_MAX_RETRIES = int(os.getenv("RATE_LIMIT_MAX_RETRIES", "3"))
RATE_LIMIT_DEFAULT_WAIT_SECONDS = float(os.getenv("RATE_LIMIT_DEFAULT_WAIT_SECONDS", "20"))
RATE_LIMIT_MAX_WAIT_SECONDS = float(os.getenv("RATE_LIMIT_MAX_WAIT_SECONDS", "60"))
PERFORMANCE_MAX_FAILURE_RATIO = float(os.getenv("PERFORMANCE_MAX_FAILURE_RATIO", "0"))
PERFORMANCE_MAX_P95_RESPONSE_TIME_MS = int(os.getenv("PERFORMANCE_MAX_P95_RESPONSE_TIME_MS", str(MAX_RESPONSE_TIME_MS)))
PERFORMANCE_LABEL_NAME = os.getenv("PERFORMANCE_LABEL_NAME", "bug")
REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT", "30"))  # seconds, used by the RequestManager
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
LOG_DIRECTORY = os.getenv("LOG_DIRECTORY", "logs")

# Repositories module: the read-only tests use a private repository of OWNER (readRepo in Postman)
READ_REPO = os.getenv("READ_REPO", "")
TOKEN_REPO_ONLY = os.getenv("TOKEN_REPO_ONLY", "")  # classic token with the repo scope only
TOKEN_NO_ADMIN = os.getenv("TOKEN_NO_ADMIN", "")  # fine-grained token without Administration
REPO_PAUSE_SECONDS = float(os.getenv("REPO_PAUSE_SECONDS", "2"))  # pause after tests that create repositories
GIST_PAUSE_SECONDS = float(os.getenv("GIST_PAUSE_SECONDS", "0.5"))  # pause after Gists tests that call the API

# Test data that does not change between runs (collection variables in Postman)
INVALID_TOKEN = "ghp_thisTokenIsInvalid000000000000000000"
NON_EXISTENT_ISSUE = 999999999
NON_EXISTENT_MILESTONE = 999999999
NON_EXISTENT_REPO = "repo-that-does-not-exist-xyz"
NON_EXISTENT_GIST = "123456789abcdef123456789"
LOCK_REASONS = ["off-topic", "too heated", "resolved", "spam"]
TEST_REPO_PREFIX = "qa-pm-"  # cleanup deletes only repositories whose name starts with this

# --- OpenAPI schema validation (core/openapi_spec.py, core/schema_validator.py) ---
# Official description of the GitHub REST API, pinned to a commit so the results are reproducible.
# To use a newer version, change the commit and run: python -m core.openapi_spec --update
OPENAPI_SPEC_URL = os.getenv(
    "OPENAPI_SPEC_URL",
    "https://raw.githubusercontent.com/github/rest-api-description/"
    "b92256ce46b5b43d8b43e016c9a8158167a23b0a/descriptions/api.github.com/api.github.com.json",
)
OPENAPI_CACHE_FILE = os.getenv("OPENAPI_CACHE_FILE", ".cache/openapi/api.github.com.json")
# true: every response is checked against the description and the result is written to the log
# off (default) | log: write one SCHEMA line per request | strict: also fail the test that made a request
# whose body does not match the description (VALIDATE_SCHEMAS=false|true|strict)
_requested_schema_mode = os.getenv("VALIDATE_SCHEMAS", "false").lower()
SCHEMA_VALIDATION_MODE = {"true": "log", "strict": "strict"}.get(_requested_schema_mode, "off")
VALIDATE_SCHEMAS = SCHEMA_VALIDATION_MODE != "off"


class Endpoints:
    USER = "/user"
    ISSUES = f"/repos/{OWNER}/{REPO}/issues"
    PUBLIC_REPOSITORY = f"/repos/{PUBLIC_OWNER}/{PUBLIC_REPO}"
    PUBLIC_ISSUES = f"{PUBLIC_REPOSITORY}/issues"
    LABELS = f"/repos/{OWNER}/{REPO}/labels"
    MILESTONES = f"/repos/{OWNER}/{REPO}/milestones"
    PUBLIC_LABELS = f"{PUBLIC_REPOSITORY}/labels"
    PUBLIC_MILESTONES = f"{PUBLIC_REPOSITORY}/milestones"
    GISTS = "/gists"
    PUBLIC_GISTS = "/gists/public"
    USER_REPOS = "/user/repos"
    READ_REPOSITORY = f"/repos/{OWNER}/{READ_REPO}"
    SEARCH_REPOSITORIES = "/search/repositories"
    SEARCH_ISSUES = "/search/issues"

    @staticmethod
    def issue(number):
        return f"/repos/{OWNER}/{REPO}/issues/{number}"

    @staticmethod
    def issue_lock(number):
        return f"/repos/{OWNER}/{REPO}/issues/{number}/lock"

    @staticmethod
    def label(name):
        """Label names can have spaces, so the name is URL-encoded."""
        return f"/repos/{OWNER}/{REPO}/labels/{quote(name, safe='')}"

    @staticmethod
    def milestone(number):
        return f"/repos/{OWNER}/{REPO}/milestones/{number}"

    @staticmethod
    def gist(gist_id):
        return f"/gists/{gist_id}"

    @staticmethod
    def repository(name):
        return f"/repos/{OWNER}/{name}"
