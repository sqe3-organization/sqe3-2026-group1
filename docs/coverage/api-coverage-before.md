# API coverage report

Logs: `test_run_20261206_baseline.log`  
Requests read: 261  
Method: Test Coverage Criteria for RESTful Web APIs (catalog in `core/api_catalog.py`).

## Coverage by criterion

| Criterion | Covered | Total | Coverage |
|---|---|---|---|
| path | 13 | 37 | 35.1 % |
| operation | 27 | 59 | 45.8 % |
| parameter | 52 | 198 | 26.3 % |
| status class | 41 | 150 | 27.3 % |
| status code | 46 | 207 | 22.2 % |

## Coverage by module

| Module | path | operation | parameter | status class | status code |
|---|---|---|---|---|---|
| issues | 3/5 (60.0 %) | 6/8 (75.0 %) | 12/49 (24.5 %) | 11/23 (47.8 %) | 15/38 (39.5 %) |
| labels | 2/5 (40.0 %) | 5/11 (45.5 %) | 8/14 (57.1 %) | 8/24 (33.3 %) | 8/32 (25.0 %) |
| milestones | 2/2 (100.0 %) | 5/5 (100.0 %) | 13/13 (100.0 %) | 8/9 (88.9 %) | 8/10 (80.0 %) |
| gists | 2/9 (22.2 %) | 4/15 (26.7 %) | 5/21 (23.8 %) | 4/42 (9.5 %) | 4/58 (6.9 %) |
| repositories | 2/9 (22.2 %) | 5/13 (38.5 %) | 8/66 (12.1 %) | 6/29 (20.7 %) | 7/42 (16.7 %) |
| search | 2/7 (28.6 %) | 2/7 (28.6 %) | 6/35 (17.1 %) | 4/23 (17.4 %) | 4/27 (14.8 %) |

## Operations of the catalog

| Module | Operation | Covered | Status codes seen | Documented codes not seen | Parameters |
|---|---|---|---|---|---|
| issues | `GET /issues` | **no** | - | 200, 304, 404, 422 | 0/12 |
| issues | `GET /user/issues` | **no** | - | 200, 304, 404 | 0/8 |
| issues | `GET /repos/{owner}/{repo}/issues` | yes | 200, 422 | 301, 404 | 3/12 |
| issues | `POST /repos/{owner}/{repo}/issues` | yes | 201, 401, 403, 404, 422 | 400, 410, 503 | 4/7 |
| issues | `GET /repos/{owner}/{repo}/issues/{issue_number}` | yes | 200, 404 | 301, 304, 410 | - |
| issues | `PATCH /repos/{owner}/{repo}/issues/{issue_number}` | yes | 200, 401, 403, 404 | 301, 410, 422, 503 | 4/9 |
| issues | `PUT /repos/{owner}/{repo}/issues/{issue_number}/lock` | yes | 204, 401, 403, 422 | 404, 410 | 1/1 |
| issues | `DELETE /repos/{owner}/{repo}/issues/{issue_number}/lock` | yes | 204 | 403, 404 | - |
| labels | `GET /repos/{owner}/{repo}/labels` | yes | 200, 404 | - | 2/2 |
| labels | `POST /repos/{owner}/{repo}/labels` | yes | 201, 401, 403, 422 | 404 | 3/3 |
| labels | `GET /repos/{owner}/{repo}/labels/{name}` | yes | 200, 404 | - | - |
| labels | `PATCH /repos/{owner}/{repo}/labels/{name}` | yes | 200, 404 | - | 3/3 |
| labels | `DELETE /repos/{owner}/{repo}/labels/{name}` | yes | 204, 404 | - | - |
| labels | `GET /repos/{owner}/{repo}/issues/{issue_number}/labels` | **no** | - | 200, 301, 404, 410 | 0/2 |
| labels | `POST /repos/{owner}/{repo}/issues/{issue_number}/labels` | **no** | - | 200, 301, 404, 410, 422 | 0/1 |
| labels | `PUT /repos/{owner}/{repo}/issues/{issue_number}/labels` | **no** | - | 200, 301, 404, 410, 422 | 0/1 |
| labels | `DELETE /repos/{owner}/{repo}/issues/{issue_number}/labels` | **no** | - | 204, 301, 404, 410 | - |
| labels | `DELETE /repos/{owner}/{repo}/issues/{issue_number}/labels/{name}` | **no** | - | 200, 301, 404, 410 | - |
| labels | `GET /repos/{owner}/{repo}/milestones/{milestone_number}/labels` | **no** | - | 200 | 0/2 |
| milestones | `GET /repos/{owner}/{repo}/milestones` | yes | 200 | 404 | 5/5 |
| milestones | `POST /repos/{owner}/{repo}/milestones` | yes | 201, 401, 403, 422 | 404 | 4/4 |
| milestones | `GET /repos/{owner}/{repo}/milestones/{milestone_number}` | yes | 200, 404 | - | - |
| milestones | `PATCH /repos/{owner}/{repo}/milestones/{milestone_number}` | yes | 200, 404, 422 | - | 4/4 |
| milestones | `DELETE /repos/{owner}/{repo}/milestones/{milestone_number}` | yes | 204, 404 | - | - |
| gists | `GET /gists` | yes | 200 | 304, 403 | 1/3 |
| gists | `POST /gists` | yes | 401, 403 | 201, 304, 404, 422 | 3/3 |
| gists | `GET /gists/public` | **no** | - | 200, 304, 403, 422 | 0/3 |
| gists | `GET /gists/starred` | **no** | - | 200, 304, 401, 403 | 0/3 |
| gists | `GET /gists/{gist_id}` | **no** | - | 200, 304, 403, 404 | - |
| gists | `PATCH /gists/{gist_id}` | yes | 404 | 200, 422 | 1/2 |
| gists | `DELETE /gists/{gist_id}` | yes | 404 | 204, 304, 403 | - |
| gists | `GET /gists/{gist_id}/commits` | **no** | - | 200, 304, 403, 404 | 0/2 |
| gists | `GET /gists/{gist_id}/forks` | **no** | - | 200, 304, 403, 404 | 0/2 |
| gists | `POST /gists/{gist_id}/forks` | **no** | - | 201, 304, 403, 404, 422 | - |
| gists | `GET /gists/{gist_id}/star` | **no** | - | 204, 304, 403, 404 | - |
| gists | `PUT /gists/{gist_id}/star` | **no** | - | 204, 304, 403, 404 | - |
| gists | `DELETE /gists/{gist_id}/star` | **no** | - | 204, 304, 403, 404 | - |
| gists | `GET /gists/{gist_id}/{sha}` | **no** | - | 200, 403, 404, 422 | - |
| gists | `GET /users/{username}/gists` | **no** | - | 200, 422 | 0/3 |
| repositories | `GET /repositories` | **no** | - | 200, 304, 422 | 0/1 |
| repositories | `GET /user/repos` | yes | 200 | 304, 401, 403, 422 | 4/9 |
| repositories | `POST /user/repos` | yes | 401, 403 | 201, 304, 400, 404, 422 | 3/18 |
| repositories | `GET /users/{username}/repos` | **no** | - | 200 | 0/5 |
| repositories | `GET /repos/{owner}/{repo}` | yes | 200, 404 | 301, 403 | - |
| repositories | `PATCH /repos/{owner}/{repo}` | yes | 404 | 200, 307, 403, 422 | 1/17 |
| repositories | `DELETE /repos/{owner}/{repo}` | yes | 404 | 204, 307, 403 | - |
| repositories | `GET /repos/{owner}/{repo}/contributors` | **no** | - | 200, 204, 403, 404 | 0/3 |
| repositories | `GET /repos/{owner}/{repo}/languages` | **no** | - | 200 | - |
| repositories | `GET /repos/{owner}/{repo}/tags` | **no** | - | 200 | 0/2 |
| repositories | `GET /repos/{owner}/{repo}/topics` | **no** | - | 200, 404 | 0/2 |
| repositories | `PUT /repos/{owner}/{repo}/topics` | **no** | - | 200, 404, 422 | 0/1 |
| repositories | `GET /repos/{owner}/{repo}/activity` | **no** | - | 200, 422 | 0/8 |
| search | `GET /search/repositories` | yes | 200, 422 | 304, 503 | 4/5 |
| search | `GET /search/issues` | yes | 200, 422 | 304, 403, 503 | 2/6 |
| search | `GET /search/code` | **no** | - | 200, 304, 403, 422, 503 | 0/5 |
| search | `GET /search/commits` | **no** | - | 200, 304 | 0/5 |
| search | `GET /search/labels` | **no** | - | 200, 304, 403, 404, 422 | 0/6 |
| search | `GET /search/topics` | **no** | - | 200, 304 | 0/3 |
| search | `GET /search/users` | **no** | - | 200, 304, 422, 503 | 0/5 |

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
