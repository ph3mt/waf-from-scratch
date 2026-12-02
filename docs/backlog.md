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
- (from 002, security, for R-02) Logs must not carry `path`, `query`, header values or any body
  unmasked. `repr(Request)` omits only the body, so R-02 must not rely on `repr` for logging;
  log only the masked, truncated (200 characters) fields the design lists.
- (from 002, security, for R-05) Build `Headers` from a list of pairs, not a generator. A
  generator's own `BaseException` propagates unchanged out of `Headers(...)`. Decide the HTTP
  answer for a request that the `Request` constructor refuses (the design lists no status for
  it); such a request must never be forwarded upstream. Build `Request` only from exact `str` and
  `bytes` values (subclasses are refused).
- (from 002, quality, tester) `test_sec8_str_subclass_cannot_bypass_validation` accepts either a
  `TypeError` or a clean value. The spec now requires `TypeError`; tighten the test to assert it.
- (from 002, security, for R-09) A rule whose `match` never returns hangs `evaluate`, and the
  engine cannot preempt it. R-09 regular expressions must be proven linear on crafted input; decide
  whether rule time limits are needed before R-09.

## In progress

## Done
