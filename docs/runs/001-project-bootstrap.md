# Run 001: Project bootstrap

Roadmap item: R-00 · Branch: feature/001-project-bootstrap · Started: 2026-12-01 05:45

| # | Phase | Agent | Result | When |
|---|-------|-------|--------|------|
| 1 | Spec | pm | 8 functional + 5 security criteria | 05:45 |
| 2 | Acceptance tests | tester | 42 tests: 36 failing because the artefacts are missing, 5 passing on existing files, 1 skipped | 06:05 |

## Notes
- The pm left four open questions in the spec, none of which changes the scope much: the build backend (setuptools proposed), the ruff rule set, actions pinned by major tag rather than by SHA, and branch protection (an owner setting).
- The pm noted that no roadmap item covers a README saying "not for production" that points to the mature alternatives. The owner decided to add it later via `/roadmap`.
- The orchestrator caught a false failure in AC-8. The test treated the pm's change to R-00's status in `docs/roadmap.md` as a forbidden change, so the developer could never have made it pass. The tester split the test: the roadmap may change only in the Status cell of the R-00 row.
- The tester's editable-install test (AC-1) skips locally because the scratch venv (Python 3.14) has no setuptools. The real `pip install -e ".[dev]"` will be run once in phase 2.
