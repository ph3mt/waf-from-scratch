# Run 001: Project bootstrap

Roadmap item: R-00 · Branch: feature/001-project-bootstrap · Started: 2026-12-01 05:45

| # | Phase | Agent | Result | When |
|---|-------|-------|--------|------|
| 1 | Spec | pm | 8 functional + 5 security criteria | 05:45 |
| 2 | Acceptance tests | tester | 42 tests: 36 failing because the artefacts are missing, 5 passing on existing files, 1 skipped | 06:05 |
| 3 | Implementation | developer | 45 passed, 3 failed (all three disputed as test defects; confirmed by the orchestrator) | 06:20 |
| 3b | Test fixes (pm ruling) | tester | ruff clean, 47 passed, 1 skipped (nested venv lacks setuptools; real `pip install -e ".[dev]"` run separately, OK) | 06:30 |
| 4 | Verification | tester | Functional PASS, Security PASS, 0 blocking findings, 4 non-blocking | 06:40 |
| 5 | Acceptance | pm | ACCEPTED (after reviewing the diff); 5 backlog entries added | 06:55 |
| 6 | CI fix (after PR) | pm + tester | CI red on all 6 jobs because of 2 acceptance-test defects; tests fixed, local run 47 passed, 1 skipped; AC-8 skips in a simulated shallow clone | 07:20 |
| 7 | Follow-up PR | orchestrator | PR #2 had been merged (05:03 UTC) before the CI fix commit a00e7ae was pushed; new PR opened with only the CI fixes | 07:40 |

## Notes
- The pm left four open questions in the spec, none of which changes the scope much: the build backend (setuptools proposed), the ruff rule set, actions pinned by major tag rather than by SHA, and branch protection (an owner setting).
- The pm noted that no roadmap item covers a README saying "not for production" that points to the mature alternatives. The owner decided to add it later via `/roadmap`.
- The orchestrator caught a false failure in AC-8. The test treated the pm's change to R-00's status in `docs/roadmap.md` as a forbidden change, so the developer could never have made it pass. The tester split the test: the roadmap may change only in the Status cell of the R-00 row.
- The tester's editable-install test (AC-1) skips locally because the scratch venv (Python 3.14) has no setuptools. The real `pip install -e ".[dev]"` will be run once in phase 2.
- The developer disputed two acceptance tests. (1) AC-3 failed only because the acceptance test file itself does not pass ruff (B905, E501, formatting). (2) The AC-1 clean-venv test checked for setuptools in the wrong interpreter, so it failed with BackendUnavailable instead of skipping. The developer refused to hide the problem with a ruff exclude. **pm ruling:** the spec stands in both cases and the tester fixes the test file. The developer's formatting-only change to `scripts/check_denylist.py` is accepted, and the orchestrator checked that the diff has no change in logic.
- The pm's first acceptance was based only on the tester's report, without the diff. The orchestrator gave it the diff (`git diff main...HEAD`, written to a scratch file because the pm has no shell). The pm reviewed it against the spec and confirmed ACCEPTED, with no scope creep and no clean-repository problems.
- No fix rounds were needed after verification.
- After the PR was opened, GitHub CI failed on every job, although every agent had verified locally (Windows, Python 3.14). Two causes:
  - The AC-8 tests diff against a local `main` ref, which the shallow `actions/checkout` clone does not have.
  - The AC-1 clean-venv test failed on macOS and Windows with Python 3.11, where the base setuptools is old and has no `wheel`, so `bdist_wheel` was unavailable.
- **pm ruling:** AC-8 stays a review check, and its tests skip when `main` is not resolvable or HEAD is `main`. The spec wording was updated, and the developer's CI file stays untouched. The AC-1 test now probes real offline wheel-build support and skips without it. CI's own `pip install -e ".[dev]"` is the AC-1 evidence. The tester fixed both tests.
- **Lesson:** local verification on one platform is not enough. Tests that depend on git history or on the host's packaging tools behave differently in CI.
- The owner merged PR #2 (merge commit e3008a0) while CI was red, before the fix commit a00e7ae was pushed, so the fixes did not reach `main`. The orchestrator assumed the PR was still open and kept waiting for its CI. It should have checked the PR state after pushing. CI on `main` stays red until the follow-up PR is merged. The fixes were opened as a separate pull request from the same branch. Its diff against `main` holds only a00e7ae and this log update. CI on the branch push of a00e7ae was green on all 6 jobs.
- **Lesson:** after pushing to a PR branch, check that the PR is still open. Merge only when CI on the PR is green.
