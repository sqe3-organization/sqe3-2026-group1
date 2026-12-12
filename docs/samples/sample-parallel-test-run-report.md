# Test run report

## Run
- Log file: test_run_20261211_004336.log
- Started at: 2026-12-11 00:43:36.227000 | duration: 0:07:55.985000
- Exit status of pytest: 1
- Hosts: university-NJx0MU | workers: gw0, gw1, main

## Totals
| Outcome | Tests |
| --- | --- |
| PASSED | 155 |
| FAILED | 14 |
| ERROR | 3 |
| SKIPPED | 0 |
| TOTAL | 172 |

Pass rate: 90.1%

## Results per module
| Module | Tests | PASSED | FAILED | ERROR | SKIPPED | Time (ms) |
| --- | --- | --- | --- | --- | --- | --- |
| gists | 35 | 35 | 0 | 0 | 0 | 87957 |
| issues | 29 | 27 | 2 | 0 | 0 | 74452 |
| labels | 24 | 21 | 3 | 0 | 0 | 89918 |
| milestones | 33 | 32 | 1 | 0 | 0 | 97577 |
| repositories | 29 | 18 | 8 | 3 | 0 | 529748 |
| search | 22 | 22 | 0 | 0 | 0 | 27547 |

## Results by type
| Value | Tests | PASSED | FAILED | ERROR | SKIPPED |
| --- | --- | --- | --- | --- | --- |
| happy_path | 88 | 84 | 2 | 2 | 0 |
| negative | 59 | 50 | 8 | 1 | 0 |
| boundary | 11 | 10 | 1 | 0 | 0 |
| e2e | 14 | 11 | 3 | 0 | 0 |

## Results by priority
| Value | Tests | PASSED | FAILED | ERROR | SKIPPED |
| --- | --- | --- | --- | --- | --- |
| p1 | 28 | 26 | 2 | 0 | 0 |
| p2 | 130 | 116 | 11 | 3 | 0 |
| p3 | 14 | 13 | 1 | 0 | 0 |

## Results by stage
| Value | Tests | PASSED | FAILED | ERROR | SKIPPED |
| --- | --- | --- | --- | --- | --- |
| smoke | 24 | 24 | 0 | 0 | 0 |
| regression | 148 | 131 | 14 | 3 | 0 |

## Slowest requests (of 460)
| Time (ms) | Status | Request |
| --- | --- | --- |
| 61702 | 403 | POST /user/repos |
| 61621 | 403 | POST /user/repos |
| 61576 | 403 | POST /user/repos |
| 61545 | 403 | POST /user/repos |
| 61525 | 403 | POST /user/repos |

## Failures
- FAILED tests/repositories/test_repositories_patch.py::test_tc_repo_patch_004_verify_that_renaming_a_repo_makes_it_available_under_the_new_name | assert 422 == 200
- FAILED tests/repositories/test_repositories_post.py::test_tc_repo_post_006_verify_that_creating_a_repo_without_name_returns_422 | AssertionError: assert 'New reposito... not be blank' == 'Validation Failed'
- FAILED tests/repositories/test_repositories_patch.py::test_tc_repo_patch_007_verify_that_an_invalid_visibility_is_rejected_and_the_repo_is_not_changed | assert 200 == 422
- FAILED tests/repositories/test_repositories_post.py::test_tc_repo_post_007_verify_that_creating_a_repo_with_a_duplicate_name_returns_422 | AssertionError: assert 'Repository creation failed.' == 'Validation Failed'
- FAILED tests/labels/test_labels_get.py::test_tc_label_get_004_verify_that_the_maximum_page_size_returns_all_labels_when_fewer_than_100_exist | AssertionError: assert 12 <= 10
- FAILED tests/issues/test_patch.py::test_tc_iss_patch_006_verify_that_an_issue_cannot_be_updated_with_an_invalid_state | assert 200 == 422
- FAILED tests/labels/test_labels_post.py::test_tc_label_post_002_verify_that_a_label_cannot_be_created_without_the_required_color | AssertionError: expected 422, got 201
- FAILED tests/repositories/test_repositories_get.py::test_tc_repo_get_002_verify_that_a_public_repo_is_accessible_without_a_token | assert 403 == 200
- ERROR tests/repositories/test_repositories_delete.py::test_tc_repo_delete_001_verify_that_deleting_a_repo_with_delete_repo_scope_returns_204 | AssertionError: Precondition failed: could not create 'qa-pm-repo-delete-7dd7f4' (403)
- FAILED tests/repositories/test_repositories_e2e_metadata.py::test_tc_repo_e2e_003_verify_the_metadata_of_a_new_repository | assert 403 == 201
- ERROR tests/repositories/test_repositories_delete.py::test_tc_repo_delete_002_verify_that_the_deleted_repo_returns_404_on_get | AssertionError: Precondition failed: could not create 'qa-pm-repo-delete-0aae9a' (403)
- FAILED tests/issues/test_e2e.py::test_tc_iss_e2e_002_verify_that_the_token_cannot_write_issues_on_another_repository | AssertionError: assert 201 in (403, 404)
- ERROR tests/repositories/test_repositories_delete.py::test_tc_repo_delete_003_verify_that_delete_without_delete_repo_scope_returns_403_and_the_repo_is_unchanged | AssertionError: Precondition failed: could not create 'qa-pm-repo-delete-1ad4a3' (403)
- FAILED tests/repositories/test_repositories_e2e.py::test_tc_repo_e2e_001_full_repository_lifecycle | assert 403 == 201
- FAILED tests/labels/test_labels_auth.py::test_tc_label_perm_001_verify_that_a_label_cannot_be_created_in_a_repository_without_write_permission | AssertionError: label 'qa-pm-label-perm-001-97b27b' still exists
- FAILED tests/repositories/test_repositories_e2e.py::test_tc_repo_e2e_002_token_with_repo_scope_but_without_delete_repo | assert 403 == 201
- FAILED tests/milestones/test_milestones_auth.py::test_tc_milestone_perm_001_verify_that_a_milestone_cannot_be_created_in_a_repository_without_write_permission | assert 403 == 200

## Errors and warnings of the framework
- Warnings: 46
- Errors: 0
