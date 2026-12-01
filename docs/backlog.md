# Backlog

Owned by the `pm` agent. Ideas and findings not yet scheduled: the pm moves them into
`docs/roadmap.md`, which decides what gets built.

## Next
- (from 001, quality) `test_ac1_editable_install_in_clean_venv` skips when the nested venv has no
  setuptools or offline wheel build support (needs `wheel` or setuptools >= 70.1). It skips on
  environment limits, never fails. The real AC-1 evidence is CI's own `pip install -e ".[dev]"`
  step on every job. Unscheduled; revisit only if it skips everywhere.
- (from 001, security) GitHub Actions are pinned to major tags (`@v4`, `@v5`), not commit SHAs.
  Spec-level accepted proposal, not an owner-recorded accepted risk. Owner to decide whether to
  pin by SHA or add it under "Accepted risks".
- (from 001, quality) `scripts/check_denylist.py` was reformatted (no behaviour change) so that
  `ruff format --check .` passes repo-wide. Informational.
- (from 001, quality) LICENSE holder is "waf-from-scratch contributors". Owner may revisit.
- (from 001, docs) `README.md` is unchanged by design: the owner wants to update it later; ask
  via `/roadmap` to schedule it. Unscheduled until then.

## In progress

## Done
