# Run 002: Engine core

Roadmap item: R-01 · Branch: feature/002-engine-core · Started: 2026-12-02 10:00

| # | Phase | Agent | Result | When |
|---|-------|-------|--------|------|
| 1 | Spec | pm | 12 functional + 12 security criteria (one review round) | 10:15 |
| 2 | Acceptance tests | tester | 134 tests: 133 failing on missing modules, 1 passing (version unchanged); ruff clean | 10:35 |
| 3 | Implementation | developer | ruff clean, 178 passed, 1 skipped, 1 failed (disputed as a test defect, confirmed by the team lead) | 10:55 |
| 3b | Test fix (pm ruling) | tester | SEC-5 set test uses a hashable rule; 179 passed, 1 skipped | 11:10 |
| 4 | Verification | tester | Functional PASS, Security FAIL: 3 blocking, 2 non-blocking; 6 new failing tests | 11:20 |
| 5 | Fix round 1 | developer | All 5 findings fixed; team lead re-run: ruff clean, 185 passed, 1 skipped | 11:35 |
| 6 | Re-verification | tester | Functional PASS, Security PASS; 3 blocking fixed, 1 new non-blocking | 11:45 |
| 7 | Acceptance | pm | ACCEPTED after diff review; spec aligned with the 6 new tests; 4 backlog entries | 11:55 |
| 8 | Pull request | team lead | opened against `main` | 12:00 |

## Notes
- Team lead review of the first draft: the spec named developer-style test files
  (`tests/test_request.py`, `tests/test_engine.py`) for the acceptance tests, and had no explicit
  mapping to the design's Security checklist. The pm moved the acceptance tests to
  `tests/acceptance/test_002_engine_core.py` (tester-owned) and added the mapping (items 2, 5
  and 6 not applicable to R-01, with reasons).
- The pm flagged five trade-offs, kept as written and reported to the owner: `evaluate` never
  raises; `KeyboardInterrupt` and `SystemExit` are re-raised, every other exception blocks;
  error details are discarded until R-02; "normalised" means structured and validated
  (decoding is R-06); a rule that never returns hangs `evaluate` (out of scope).
- The tester found that the 001 test `test_ac8_roadmap_only_r00_status_changes` now fails on
  this branch: it allows only the R-00 row of `docs/roadmap.md` to differ from `main`, so the
  pm's R-01 status change breaks it. The team lead confirmed it (134 failed = 133 new + this
  one). It is a R-00 scope check that every later branch will trip; sent to the pm for a ruling.
- **pm ruling:** 001 AC-8 was a scope check for the R-00 change only, verified by diff review.
  The pm clarified the AC-8 wording in `docs/specs/001-project-bootstrap.md`; the tester removed
  the two automated AC-8 tests and their helpers, with no replacement skip. After the change the
  team lead re-ran everything: ruff clean, 46 passed, 133 failed (all 002, missing modules),
  1 skipped.
- The developer disputed `test_sec5_set_of_rules_refused`: it puts a `SimpleNamespace` rule in
  a set, but `SimpleNamespace` is unhashable, so the test raises `TypeError` before `evaluate`
  is called. The tester's own report had said the namespace was hashable. The team lead
  reproduced the failure; sent to the pm for a ruling.
- **pm ruling:** SEC-5 stands, the test was wrong. The pm clarified the SEC-5 wording (hashable
  rule in the set) and the tester fixed the test with a frozen dataclass.
- Security verification found three blocking issues that the acceptance tests had missed:
  (1) a `str` subclass can override `in` and iteration and get CR/LF past the `Request` and
  `Headers` validation; (2) a rule `id` that is a `str` subclass reaches the `Verdict` unchanged
  and controls its repr; (3) `repr(Request)` prints the full body, a trap for R-02 logging.
  The tester added 6 acceptance tests for them (team lead confirmed: 6 failed, 179 passed,
  1 skipped). Fix round 1 goes to the developer.
- Fix round 1: the developer refused non-exact `str` with `TypeError`, copied rule ids to a
  plain `str`, hid `body` from `repr(Request)`, wrapped iterable errors in `Headers`, and gave
  `Headers` a count-only repr. The re-verification passed. One new non-blocking finding:
  `BaseException` subclasses raised by the caller's iterable propagate out of `Headers(...)`.
- The pm accepted after reviewing the full diff. The team lead checked the verdict against the
  report: no `[blocking]` finding is still open. The pm updated SEC-6, SEC-8 and the
  Request/Headers sections so the spec matches the tests the tester added. The team lead
  checked that the new "exact bytes" wording matches the code. Backlog: R-02 must not log
  path, query, header or body values unmasked; R-05 builds `Headers` from a list and decides
  the HTTP answer for a request the constructor refuses; tighten the str-subclass test to
  assert `TypeError`; R-09 rule time limits.
- **Lesson:** the acceptance tests covered every written criterion, but the first security
  pass still found three bypasses (str subclasses, rule-id repr, body in repr). Probing beyond
  the spec is where verification earns its keep.
