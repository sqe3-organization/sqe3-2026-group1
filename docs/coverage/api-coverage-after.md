# API coverage report

Logs: `test_run_20261206_after.log`  
Requests read: 323  
Method: Test Coverage Criteria for RESTful Web APIs (catalog in `core/api_catalog.py`).

## Coverage by criterion

| Criterion | Covered | Total | Coverage |
|---|---|---|---|
| path | 37 | 37 | 100.0 % |
| operation | 59 | 59 | 100.0 % |
| parameter | 107 | 198 | 54.0 % |
| status class | 82 | 150 | 54.7 % |
| status code | 88 | 207 | 42.5 % |

## Coverage by module

| Module | path | operation | parameter | status class | status code |
|---|---|---|---|---|---|
| issues | 5/5 (100.0 %) | 8/8 (100.0 %) | 29/49 (59.2 %) | 13/23 (56.5 %) | 17/38 (44.7 %) |
| labels | 5/5 (100.0 %) | 11/11 (100.0 %) | 11/14 (78.6 %) | 17/24 (70.8 %) | 18/32 (56.2 %) |
| milestones | 2/2 (100.0 %) | 5/5 (100.0 %) | 13/13 (100.0 %) | 8/9 (88.9 %) | 8/10 (80.0 %) |
| gists | 9/9 (100.0 %) | 15/15 (100.0 %) | 11/21 (52.4 %) | 17/42 (40.5 %) | 17/58 (29.3 %) |
| repositories | 9/9 (100.0 %) | 13/13 (100.0 %) | 21/66 (31.8 %) | 16/29 (55.2 %) | 17/42 (40.5 %) |
| search | 7/7 (100.0 %) | 7/7 (100.0 %) | 22/35 (62.9 %) | 11/23 (47.8 %) | 11/27 (40.7 %) |

## Operations of the catalog

| Module | Operation | Covered | Status codes seen | Documented codes not seen | Parameters |
|---|---|---|---|---|---|
| issues | `GET /issues` | yes | 200 | 304, 404, 422 | 6/12 |
| issues | `GET /user/issues` | yes | 200 | 304, 404 | 5/8 |
| issues | `GET /repos/{owner}/{repo}/issues` | yes | 200, 422 | 301, 404 | 8/12 |
| issues | `POST /repos/{owner}/{repo}/issues` | yes | 201, 401, 403, 404, 422 | 400, 410, 503 | 5/7 |
| issues | `GET /repos/{owner}/{repo}/issues/{issue_number}` | yes | 200, 404 | 301, 304, 410 | - |
| issues | `PATCH /repos/{owner}/{repo}/issues/{issue_number}` | yes | 200, 401, 403, 404 | 301, 410, 422, 503 | 4/9 |
| issues | `PUT /repos/{owner}/{repo}/issues/{issue_number}/lock` | yes | 204, 401, 403, 422 | 404, 410 | 1/1 |
| issues | `DELETE /repos/{owner}/{repo}/issues/{issue_number}/lock` | yes | 204 | 403, 404 | - |
| labels | `GET /repos/{owner}/{repo}/labels` | yes | 200, 404 | - | 2/2 |
| labels | `POST /repos/{owner}/{repo}/labels` | yes | 201, 401, 403, 422 | 404 | 3/3 |
| labels | `GET /repos/{owner}/{repo}/labels/{name}` | yes | 200, 404 | - | - |
| labels | `PATCH /repos/{owner}/{repo}/labels/{name}` | yes | 200, 404 | - | 3/3 |
| labels | `DELETE /repos/{owner}/{repo}/labels/{name}` | yes | 204, 404 | - | - |
| labels | `GET /repos/{owner}/{repo}/issues/{issue_number}/labels` | yes | 200, 404 | 301, 410 | 1/2 |
| labels | `POST /repos/{owner}/{repo}/issues/{issue_number}/labels` | yes | 200, 404, 422 | 301, 410 | 1/1 |
| labels | `PUT /repos/{owner}/{repo}/issues/{issue_number}/labels` | yes | 200 | 301, 404, 410, 422 | 1/1 |
| labels | `DELETE /repos/{owner}/{repo}/issues/{issue_number}/labels` | yes | 204 | 301, 404, 410 | - |
| labels | `DELETE /repos/{owner}/{repo}/issues/{issue_number}/labels/{name}` | yes | 200, 404 | 301, 410 | - |
| labels | `GET /repos/{owner}/{repo}/milestones/{milestone_number}/labels` | yes | 200 | - | 0/2 |
| milestones | `GET /repos/{owner}/{repo}/milestones` | yes | 200 | 404 | 5/5 |
| milestones | `POST /repos/{owner}/{repo}/milestones` | yes | 201, 401, 403, 422 | 404 | 4/4 |
| milestones | `GET /repos/{owner}/{repo}/milestones/{milestone_number}` | yes | 200, 404 | - | - |
| milestones | `PATCH /repos/{owner}/{repo}/milestones/{milestone_number}` | yes | 200, 404, 422 | - | 4/4 |
| milestones | `DELETE /repos/{owner}/{repo}/milestones/{milestone_number}` | yes | 204, 404 | - | - |
| gists | `GET /gists` | yes | 200 | 304, 403 | 1/3 |
| gists | `POST /gists` | yes | 401, 403 | 201, 304, 404, 422 | 3/3 |
| gists | `GET /gists/public` | yes | 200 | 304, 403, 422 | 2/3 |
| gists | `GET /gists/starred` | yes | 401 | 200, 304, 403 | 0/3 |
| gists | `GET /gists/{gist_id}` | yes | 200 | 304, 403, 404 | - |
| gists | `PATCH /gists/{gist_id}` | yes | 404 | 200, 422 | 1/2 |
| gists | `DELETE /gists/{gist_id}` | yes | 404 | 204, 304, 403 | - |
| gists | `GET /gists/{gist_id}/commits` | yes | 200, 404 | 304, 403 | 1/2 |
| gists | `GET /gists/{gist_id}/forks` | yes | 200, 404 | 304, 403 | 1/2 |
| gists | `POST /gists/{gist_id}/forks` | yes | 404 | 201, 304, 403, 422 | - |
| gists | `GET /gists/{gist_id}/star` | yes | 404 | 204, 304, 403 | - |
| gists | `PUT /gists/{gist_id}/star` | yes | 404 | 204, 304, 403 | - |
| gists | `DELETE /gists/{gist_id}/star` | yes | 404 | 204, 304, 403 | - |
| gists | `GET /gists/{gist_id}/{sha}` | yes | 200 | 403, 404, 422 | - |
| gists | `GET /users/{username}/gists` | yes | 200 | 422 | 2/3 |
| repositories | `GET /repositories` | yes | 200 | 304, 422 | 1/1 |
| repositories | `GET /user/repos` | yes | 200 | 304, 401, 403, 422 | 4/9 |
| repositories | `POST /user/repos` | yes | 401, 403 | 201, 304, 400, 404, 422 | 5/18 |
| repositories | `GET /users/{username}/repos` | yes | 200 | - | 4/5 |
| repositories | `GET /repos/{owner}/{repo}` | yes | 200, 404 | 301, 403 | - |
| repositories | `PATCH /repos/{owner}/{repo}` | yes | 404 | 200, 307, 403, 422 | 1/17 |
| repositories | `DELETE /repos/{owner}/{repo}` | yes | 404 | 204, 307, 403 | - |
| repositories | `GET /repos/{owner}/{repo}/contributors` | yes | 200, 404 | 204, 403 | 2/3 |
| repositories | `GET /repos/{owner}/{repo}/languages` | yes | 200 | - | - |
| repositories | `GET /repos/{owner}/{repo}/tags` | yes | 200 | - | 1/2 |
| repositories | `GET /repos/{owner}/{repo}/topics` | yes | 200, 404 | - | 0/2 |
| repositories | `PUT /repos/{owner}/{repo}/topics` | yes | 404 | 200, 422 | 1/1 |
| repositories | `GET /repos/{owner}/{repo}/activity` | yes | 200 | 422 | 2/8 |
| search | `GET /search/repositories` | yes | 200, 422 | 304, 503 | 5/5 |
| search | `GET /search/issues` | yes | 200, 422 | 304, 403, 503 | 2/6 |
| search | `GET /search/code` | yes | 200 | 304, 403, 422, 503 | 2/5 |
| search | `GET /search/commits` | yes | 200 | 304 | 4/5 |
| search | `GET /search/labels` | yes | 200, 422 | 304, 403, 404 | 5/6 |
| search | `GET /search/topics` | yes | 200 | 304 | 2/3 |
| search | `GET /search/users` | yes | 200, 422 | 304, 503 | 2/5 |

## Other findings

Status codes returned by GitHub that the documentation of the operation does not list (they are not counted in the metric):

| Operation | Codes |
|---|---|
| `DELETE /repos/{owner}/{repo}/labels/{name}` | 404 |
| `PATCH /repos/{owner}/{repo}/issues/{issue_number}` | 401 |
| `PATCH /repos/{owner}/{repo}/labels/{name}` | 404 |
| `PATCH /repos/{owner}/{repo}/milestones/{milestone_number}` | 404, 422 |
| `POST /gists` | 401 |
| `POST /repos/{owner}/{repo}/issues` | 401 |
| `POST /repos/{owner}/{repo}/labels` | 401, 403 |
| `POST /repos/{owner}/{repo}/milestones` | 401, 403 |
| `PUT /repos/{owner}/{repo}/issues/{issue_number}/lock` | 401 |

Requests to endpoints outside the catalog (preconditions and helpers):

| Request | Times |
|---|---|
| `GET /user` | 1 |
