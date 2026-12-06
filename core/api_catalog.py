"""Catalog of the GitHub REST API operations that the framework is expected to cover.

It is the "100 %" of the coverage metric (core/api_coverage.py). For each module of the team it lists
the operations documented on the matching page of https://docs.github.com/en/rest that apply to a
personal account (operations only for organizations, enterprises or GitHub Apps are out of scope):

    issues        /rest/issues/issues        labels      /rest/issues/labels
    milestones    /rest/issues/milestones    gists       /rest/gists/gists
    repositories  /rest/repos/repos          search      /rest/search/search

Each operation keeps what the documentation of that operation declares:
- path:        the path template; {name} is a path parameter
- statuses:    the documented HTTP status codes of the response
- parameters:  the documented query parameters (GET) or body parameters (POST, PATCH, PUT)

The catalog is written by hand on purpose: the class material suggests building the table of
possible tests from the documentation, and a short catalog is easier to review than the full
OpenAPI description of GitHub (more than 1,000 operations).
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Operation:
    """One documented operation: a method on a path template, with its status codes and parameters."""

    module: str
    method: str
    path: str
    statuses: tuple
    parameters: tuple = ()

    @property
    def key(self):
        return f"{self.method} {self.path}"


def _operations(module, rows):
    return [Operation(module, method, path, tuple(statuses), tuple(parameters))
            for method, path, statuses, parameters in rows]


REPO_PATH = "/repos/{owner}/{repo}"
LIST_PAGINATION = ("per_page", "page")

ISSUES = _operations("issues", [
    ("GET", "/issues", (200, 304, 404, 422),
     ("filter", "state", "labels", "sort", "direction", "since", "collab", "orgs", "owned", "pulls") + LIST_PAGINATION),
    ("GET", "/user/issues", (200, 304, 404),
     ("filter", "state", "labels", "sort", "direction", "since") + LIST_PAGINATION),
    ("GET", f"{REPO_PATH}/issues", (200, 301, 404, 422),
     ("milestone", "state", "assignee", "type", "creator", "mentioned", "labels", "sort", "direction", "since")
     + LIST_PAGINATION),
    ("POST", f"{REPO_PATH}/issues", (201, 400, 403, 404, 410, 422, 503),
     ("title", "body", "assignee", "milestone", "labels", "assignees", "type")),
    ("GET", f"{REPO_PATH}/issues/{{issue_number}}", (200, 301, 304, 404, 410), ()),
    ("PATCH", f"{REPO_PATH}/issues/{{issue_number}}", (200, 301, 403, 404, 410, 422, 503),
     ("title", "body", "assignee", "state", "state_reason", "milestone", "labels", "assignees", "type")),
    ("PUT", f"{REPO_PATH}/issues/{{issue_number}}/lock", (204, 403, 404, 410, 422), ("lock_reason",)),
    ("DELETE", f"{REPO_PATH}/issues/{{issue_number}}/lock", (204, 403, 404), ()),
])

LABELS = _operations("labels", [
    ("GET", f"{REPO_PATH}/labels", (200, 404), LIST_PAGINATION),
    ("POST", f"{REPO_PATH}/labels", (201, 404, 422), ("name", "color", "description")),
    ("GET", f"{REPO_PATH}/labels/{{name}}", (200, 404), ()),
    ("PATCH", f"{REPO_PATH}/labels/{{name}}", (200,), ("new_name", "color", "description")),
    ("DELETE", f"{REPO_PATH}/labels/{{name}}", (204,), ()),
    ("GET", f"{REPO_PATH}/issues/{{issue_number}}/labels", (200, 301, 404, 410), LIST_PAGINATION),
    ("POST", f"{REPO_PATH}/issues/{{issue_number}}/labels", (200, 301, 404, 410, 422), ("labels",)),
    ("PUT", f"{REPO_PATH}/issues/{{issue_number}}/labels", (200, 301, 404, 410, 422), ("labels",)),
    ("DELETE", f"{REPO_PATH}/issues/{{issue_number}}/labels", (204, 301, 404, 410), ()),
    ("DELETE", f"{REPO_PATH}/issues/{{issue_number}}/labels/{{name}}", (200, 301, 404, 410), ()),
    ("GET", f"{REPO_PATH}/milestones/{{milestone_number}}/labels", (200,), LIST_PAGINATION),
])

MILESTONES = _operations("milestones", [
    ("GET", f"{REPO_PATH}/milestones", (200, 404), ("state", "sort", "direction") + LIST_PAGINATION),
    ("POST", f"{REPO_PATH}/milestones", (201, 404, 422), ("title", "state", "description", "due_on")),
    ("GET", f"{REPO_PATH}/milestones/{{milestone_number}}", (200, 404), ()),
    ("PATCH", f"{REPO_PATH}/milestones/{{milestone_number}}", (200,), ("title", "state", "description", "due_on")),
    ("DELETE", f"{REPO_PATH}/milestones/{{milestone_number}}", (204, 404), ()),
])

GISTS = _operations("gists", [
    ("GET", "/gists", (200, 304, 403), ("since",) + LIST_PAGINATION),
    ("POST", "/gists", (201, 304, 403, 404, 422), ("description", "files", "public")),
    ("GET", "/gists/public", (200, 304, 403, 422), ("since",) + LIST_PAGINATION),
    ("GET", "/gists/starred", (200, 304, 401, 403), ("since",) + LIST_PAGINATION),
    ("GET", "/gists/{gist_id}", (200, 304, 403, 404), ()),
    ("PATCH", "/gists/{gist_id}", (200, 404, 422), ("description", "files")),
    ("DELETE", "/gists/{gist_id}", (204, 304, 403, 404), ()),
    ("GET", "/gists/{gist_id}/commits", (200, 304, 403, 404), LIST_PAGINATION),
    ("GET", "/gists/{gist_id}/forks", (200, 304, 403, 404), LIST_PAGINATION),
    ("POST", "/gists/{gist_id}/forks", (201, 304, 403, 404, 422), ()),
    ("GET", "/gists/{gist_id}/star", (204, 304, 403, 404), ()),
    ("PUT", "/gists/{gist_id}/star", (204, 304, 403, 404), ()),
    ("DELETE", "/gists/{gist_id}/star", (204, 304, 403, 404), ()),
    ("GET", "/gists/{gist_id}/{sha}", (200, 403, 404, 422), ()),
    ("GET", "/users/{username}/gists", (200, 422), ("since",) + LIST_PAGINATION),
])

REPOSITORIES = _operations("repositories", [
    ("GET", "/repositories", (200, 304, 422), ("since",)),
    ("GET", "/user/repos", (200, 304, 401, 403, 422),
     ("visibility", "affiliation", "type", "sort", "direction", "since", "before") + LIST_PAGINATION),
    ("POST", "/user/repos", (201, 304, 400, 401, 403, 404, 422),
     ("name", "description", "homepage", "private", "has_issues", "has_projects", "has_wiki",
      "has_discussions", "team_id", "auto_init", "gitignore_template", "license_template",
      "allow_squash_merge", "allow_merge_commit", "allow_rebase_merge", "allow_auto_merge",
      "delete_branch_on_merge", "is_template")),
    ("GET", "/users/{username}/repos", (200,), ("type", "sort", "direction") + LIST_PAGINATION),
    ("GET", REPO_PATH, (200, 301, 403, 404), ()),
    ("PATCH", REPO_PATH, (200, 307, 403, 404, 422),
     ("name", "description", "homepage", "private", "visibility", "has_issues", "has_projects", "has_wiki",
      "is_template", "default_branch", "allow_squash_merge", "allow_merge_commit", "allow_rebase_merge",
      "allow_auto_merge", "delete_branch_on_merge", "archived", "allow_forking")),
    ("DELETE", REPO_PATH, (204, 307, 403, 404), ()),
    ("GET", f"{REPO_PATH}/contributors", (200, 204, 403, 404), ("anon",) + LIST_PAGINATION),
    ("GET", f"{REPO_PATH}/languages", (200,), ()),
    ("GET", f"{REPO_PATH}/tags", (200,), LIST_PAGINATION),
    ("GET", f"{REPO_PATH}/topics", (200, 404), LIST_PAGINATION),
    ("PUT", f"{REPO_PATH}/topics", (200, 404, 422), ("names",)),
    ("GET", f"{REPO_PATH}/activity", (200, 422),
     ("direction", "before", "after", "ref", "actor", "time_period", "activity_type", "per_page")),
])

SEARCH = _operations("search", [
    ("GET", "/search/repositories", (200, 304, 422, 503), ("q", "sort", "order") + LIST_PAGINATION),
    ("GET", "/search/issues", (200, 304, 403, 422, 503), ("q", "sort", "order", "advanced_search") + LIST_PAGINATION),
    ("GET", "/search/code", (200, 304, 403, 422, 503), ("q", "sort", "order") + LIST_PAGINATION),
    ("GET", "/search/commits", (200, 304), ("q", "sort", "order") + LIST_PAGINATION),
    ("GET", "/search/labels", (200, 304, 403, 404, 422), ("repository_id", "q", "sort", "order") + LIST_PAGINATION),
    ("GET", "/search/topics", (200, 304), ("q",) + LIST_PAGINATION),
    ("GET", "/search/users", (200, 304, 422, 503), ("q", "sort", "order") + LIST_PAGINATION),
])

CATALOG = ISSUES + LABELS + MILESTONES + GISTS + REPOSITORIES + SEARCH
MODULES = ("issues", "labels", "milestones", "gists", "repositories", "search")
