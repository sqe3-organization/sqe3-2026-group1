# Test run report

## Run
- Log file: test_run_20261205_023644.log
- Started at: 2026-12-05 02:36:44.953000 | duration: 0:01:55.194000
- Exit status of pytest: 1
- Hosts: university-NJx0MU | workers: gw0, gw1, main

## Totals
| Outcome | Tests |
| --- | --- |
| PASSED | 114 |
| FAILED | 12 |
| ERROR | 11 |
| SKIPPED | 0 |
| TOTAL | 137 |

Pass rate: 83.2%

## Results per module
| Module | Tests | PASSED | FAILED | ERROR | SKIPPED | Time (ms) |
| --- | --- | --- | --- | --- | --- | --- |
| gists | 22 | 22 | 0 | 0 | 0 | 49052 |
| issues | 24 | 22 | 2 | 0 | 0 | 61323 |
| labels | 18 | 16 | 2 | 0 | 0 | 14000 |
| milestones | 27 | 27 | 0 | 0 | 0 | 17947 |
| repositories | 26 | 7 | 8 | 11 | 0 | 50264 |
| search | 20 | 20 | 0 | 0 | 0 | 17361 |

## Results by type
| Value | Tests | PASSED | FAILED | ERROR | SKIPPED |
| --- | --- | --- | --- | --- | --- |
| happy_path | 76 | 65 | 4 | 7 | 0 |
| negative | 50 | 41 | 5 | 4 | 0 |
| boundary | 8 | 7 | 1 | 0 | 0 |
| e2e | 3 | 1 | 2 | 0 | 0 |

## Results by priority
| Value | Tests | PASSED | FAILED | ERROR | SKIPPED |
| --- | --- | --- | --- | --- | --- |
| p1 | 27 | 25 | 2 | 0 | 0 |
| p2 | 99 | 79 | 9 | 11 | 0 |
| p3 | 11 | 10 | 1 | 0 | 0 |

## Results by stage
| Value | Tests | PASSED | FAILED | ERROR | SKIPPED |
| --- | --- | --- | --- | --- | --- |
| smoke | 23 | 21 | 2 | 0 | 0 |
| regression | 114 | 93 | 10 | 11 | 0 |

## Slowest requests (of 293)
| Time (ms) | Status | Request |
| --- | --- | --- |
| 1717 | 201 | POST /gists |
| 1534 | 200 | PATCH /repos/lili-l0p/sqe3-issues-test/issues/71 |
| 1481 | 200 | PATCH /repos/lili-l0p/sqe3-issues-test/issues/66 |
| 1445 | 200 | PATCH /repos/lili-l0p/sqe3-issues-test/issues/72 |
| 1437 | 201 | POST /gists |

## Failures
- FAILED tests/repositories/test_repositories_post.py::test_tc_repo_post_001_verify_that_creating_a_repo_with_only_name_returns_201 | assert 403 == 201
- FAILED tests/repositories/test_repositories_post.py::test_tc_repo_post_002_verify_that_creating_a_repo_with_name_description_and_private_false_returns_201 | assert 403 == 201
- FAILED tests/repositories/test_repositories_post.py::test_tc_repo_post_003_verify_that_the_created_repo_is_immediately_reachable_by_get | assert 403 == 201
- FAILED tests/repositories/test_repositories_post.py::test_tc_repo_post_004_verify_that_the_api_does_not_create_a_repo_without_a_token | AssertionError
- FAILED tests/repositories/test_repositories_post.py::test_tc_repo_post_006_verify_that_creating_a_repo_without_name_returns_422 | assert 403 == 422
- ERROR tests/repositories/test_repositories_post.py::test_tc_repo_post_007_verify_that_creating_a_repo_with_a_duplicate_name_returns_422 | AssertionError: Precondition failed: could not create 'qa-pm-repo-shared-pub-d8b213' (403)
- FAILED tests/repositories/test_repositories_post.py::test_tc_repo_post_008_verify_that_a_repo_created_without_the_private_field_is_public_by_default | assert 403 == 201
- ERROR tests/repositories/test_repositories_patch.py::test_tc_repo_patch_001_verify_that_only_the_description_changes_when_patching_description | AssertionError: Precondition failed: could not create 'qa-pm-repo-patch-a99af9' (403)
- ERROR tests/repositories/test_repositories_patch.py::test_tc_repo_patch_002_verify_that_updated_at_advances_after_a_patch | AssertionError: Precondition failed: could not create 'qa-pm-repo-patch-abfa5e' (403)
- ERROR tests/repositories/test_repositories_patch.py::test_tc_repo_patch_003_verify_that_the_description_persists_after_a_get | AssertionError: Precondition failed: could not create 'qa-pm-repo-patch-c51239' (403)
- ERROR tests/repositories/test_repositories_patch.py::test_tc_repo_patch_004_verify_that_renaming_a_repo_makes_it_available_under_the_new_name | AssertionError: Precondition failed: could not create 'qa-pm-repo-patch-062090' (403)
- ERROR tests/repositories/test_repositories_patch.py::test_tc_repo_patch_006_verify_that_patch_with_a_token_without_admin_permission_returns_403 | AssertionError: Precondition failed: could not create 'qa-pm-repo-patch-128470' (403)
- ERROR tests/repositories/test_repositories_patch.py::test_tc_repo_patch_007_verify_that_an_invalid_visibility_is_rejected_and_the_repo_is_not_changed | AssertionError: Precondition failed: could not create 'qa-pm-repo-patch-147dc8' (403)
- FAILED tests/labels/test_labels_get.py::test_tc_label_get_004_verify_that_the_maximum_page_size_returns_all_labels_when_fewer_than_100_exist | AssertionError: assert 12 <= 10
- FAILED tests/issues/test_patch.py::test_tc_iss_patch_006_verify_that_an_issue_cannot_be_updated_with_an_invalid_state | assert 200 == 422
- FAILED tests/labels/test_labels_post.py::test_tc_label_post_002_verify_that_a_label_cannot_be_created_without_the_required_color | AssertionError: expected 422, got 201
- ERROR tests/repositories/test_repositories_get.py::test_tc_repo_get_002_verify_that_a_public_repo_is_accessible_without_a_token | AssertionError: Precondition failed: could not create 'qa-pm-repo-shared-pub-21d9ea' (403)
- ERROR tests/repositories/test_repositories_delete.py::test_tc_repo_delete_001_verify_that_deleting_a_repo_with_delete_repo_scope_returns_204 | AssertionError: Precondition failed: could not create 'qa-pm-repo-delete-73f753' (403)
- ERROR tests/repositories/test_repositories_delete.py::test_tc_repo_delete_002_verify_that_the_deleted_repo_returns_404_on_get | AssertionError: Precondition failed: could not create 'qa-pm-repo-delete-317f96' (403)
- ERROR tests/repositories/test_repositories_delete.py::test_tc_repo_delete_003_verify_that_delete_without_delete_repo_scope_returns_403_and_the_repo_is_unchanged | AssertionError: Precondition failed: could not create 'qa-pm-repo-delete-030b86' (403)
- FAILED tests/issues/test_e2e.py::test_tc_iss_e2e_002_verify_that_the_token_cannot_write_issues_on_another_repository | AssertionError: assert 201 in (403, 404)
- FAILED tests/repositories/test_repositories_e2e.py::test_tc_repo_e2e_001_full_repository_lifecycle | assert 403 == 201
- FAILED tests/repositories/test_repositories_e2e.py::test_tc_repo_e2e_002_token_with_repo_scope_but_without_delete_repo | assert 403 == 201

## Errors and warnings of the framework
- Warnings: 17
- Errors: 0
