# Run 002: Engine core

Roadmap item: R-01 · Branch: feature/002-engine-core · Started: 2026-12-02 10:00

| # | Phase | Agent | Result | When |
|---|-------|-------|--------|------|
| 1 | Spec | pm | 12 functional + 12 security criteria (one review round) | 10:15 |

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
