# Test report 002: Engine core

Functional: PASS
Security: FAIL
Verdict: FAIL

| Criterion | Test(s) | Result |
|---|---|---|
| AC-1 | ac1_request_fields, ac1_empty_query_body_ipv6, ac1_edge_raw_values_and_field_order | pass |
| AC-2 | ac2_request_immutable_and_hashable, ac2_headers_public_api_subset, ac2_edge_headers_equality_hash_and_no_mutation | pass |
| AC-3 | ac3_case_insensitive_lookup, ac3_edge_ascii_only_folding_and_empty | pass |
| AC-4 | ac4_repeated_names_kept_in_order, ac4_edge_return_types_and_odd_values | pass |
| AC-5 | ac5_no_rules_allows (x2), ac5_edge_allow_verdict_shape | pass |
| AC-6 | ac6_no_rule_matches_allows, ac6_edge_tuple_of_rules_and_score_zero_rule | pass |
| AC-7 | ac7_block_and_allow_by_path, ac7_edge_no_decoding_before_match | pass |
| AC-8 | ac8_first_match_wins_and_stops, ac8_edge_duplicate_ids_not_checked | pass |
| AC-9 | ac9_match_receives_same_object | pass |
| AC-10 | ac10_header_match_case_insensitive, ac10_edge_value_is_case_sensitive_and_absent_header | pass |
| AC-11 | ac11_verdict_fields_frozen_and_action_values, ac11_edge_verdict_value_equality_and_hash | pass |
| AC-12 | ac12_version_unchanged, ac12_edge_no_runtime_dependencies_and_new_modules_exist | pass |
| SEC-1 | sec1_rule_exception_fails_closed (x10), sec1_edge_* | pass |
| SEC-2 | sec2_custom_baseexception_fails_closed, sec2_keyboardinterrupt_propagates, sec2_systemexit_propagates_with_code, sec2_edge_* | pass |
| SEC-3 | sec3_invalid_rule_fails_closed_before_any_match (x12), sec3_edge_* | pass |
| SEC-4 | sec4_non_bool_result_fails_closed (x8), sec4_true_and_false_accepted, sec4_edge_* | pass |
| SEC-5 | sec5_bad_request_fails_closed (x6), sec5_bad_rules_fails_closed (x8), sec5_set_of_rules_refused, sec5_edge_* | pass |
| SEC-6 | sec6_verdict_has_no_exception_text, sec6_edge_* | pass (but see finding 2) |
| SEC-7 | sec7_no_output_and_no_log_records | pass |
| SEC-8 | sec8_request_type_errors, sec8_headers_*, sec8_request_value_errors, sec8_header_value_errors, sec8_messages_do_not_echo_value | pass (but see finding 1) |
| SEC-9 | sec9a_engine_does_no_io, sec9b_import_pulls_no_network_modules, sec9b_edge_* | pass |
| SEC-10 | sec10_inputs_unchanged, sec10_rule_cannot_mutate_request, sec10_edge_* | pass |
| SEC-11 | sec11_deterministic_100_calls, sec11_no_state_between_requests, sec11_edge_* | pass |
| SEC-12 | sec12_large_request_builds_and_evaluates, sec12_many_rules_in_time, sec12_edge_* | pass |
| Round 1 findings (new tests) | sec8_str_subclass_cannot_bypass_validation (x3), sec8_str_subclass_header_cannot_bypass_validation, sec6_rule_id_subclass_cannot_control_verdict_repr, sec6_request_repr_does_not_contain_body | FAIL (6) |

## Commands
From scratch/.venv at HEAD ca3d567 plus the working tree (test fix for SEC-5 set case, new tests):
- `ruff check .`: All checks passed!
- `ruff format --check .`: 26 files already formatted
- `pytest` before the new finding tests: 179 passed, 1 skipped. After adding them: 179 passed, 6 failed (the new finding tests only), 1 skipped.
- The 001 AC-8 checks were retired by pm ruling; the other 001 tests pass.

## Security checklist
| Check | Result | Notes |
|---|---|---|
| Hostile input | fail | Huge input fine (50 MB header value and 20 MB path validate in about 15 ms; 10 000 rules fine). Rule exceptions, `__bool__`/`__eq__` raising results, recursion, a rule that appends to the list during evaluation, a self-containing list: all fail closed or are handled, no traceback. Kelvin sign U+212A does not fold to `k`. Failure: `str` subclasses bypass CR/LF/space validation (finding 1). |
| Secrets | pass | No secret in verdict, logs or messages. Chained cause/context of constructor errors is `None`, so the library message (which echoes the IP) is not attached. |
| Data exposure | fail | `repr(Request)` prints the full body (finding 3). `repr(Headers)` is the opaque default and leaks nothing. |
| Injection | fail | CR/LF header-injection guard is defeated by a `str` subclass (finding 1). No interpreter, path or SQL sink exists in this item. |
| Network surface | n/a | No service in R-01. |
| Dependencies | pass | `[project] dependencies` still empty; no new dependency; `git diff main...HEAD` touches only the files in scope. |
| Clean repository | pass | Only synthetic values (`example.com`, 192.0.2.10, `TOPSECRET-7f3a`); no real names. |
| Project-specific | pass / see notes | WAF robustness: see Hostile input. Evasion through encoding: n/a, raw values stored. ReDoS: no regular expression in `src/` (only set and substring tests), linear time confirmed. Fail closed: pass, including `BaseException` subclasses; `KeyboardInterrupt`/`SystemExit` (and subclasses) re-raised as specified. Smuggling: n/a. Bind address: n/a. Logs: engine writes nothing; see findings 2 and 3. |

## Findings
1. [blocking] Validation bypass with `str` subclasses. `Request` and `Headers` accept any `isinstance(x, str)` and validate with `in` and iteration, which a subclass can override. Evidence (`scratch/probe002.py`): `class Liar(str)` with `__iter__` returning `"a"` and `__contains__` returning `False` is accepted for `method`, `path`, `query`, header name and header value, and stored with `"x\r\nInjected: 1"` intact. This defeats the CR/LF guard that SEC-8 says exists. Practical risk is low while the proxy (R-05) builds requests from decoded wire data (exact `str`), but it is a validation bypass and an input-hardening gap. Suggested fix: require `type(x) is str` or normalise with `str.__str__`/slicing copy before validating. Tests: `sec8_str_subclass_cannot_bypass_validation`, `sec8_str_subclass_header_cannot_bypass_validation`. The pm and owner decide if this is an accepted risk.
2. [blocking] A rule `id` that is a `str` subclass is placed in the `Verdict` unchanged, so it controls `repr(verdict)`. Evidence: `LeakId("R")` with `__repr__` returning a marker prints `rule_id=<marker>` in a fail-closed verdict (SEC-6 intent: verdict fields are plain data). Same fix as finding 1 (exact `str` for rule ids, or copy to a plain `str`). Test: `sec6_rule_id_subclass_cannot_control_verdict_repr`.
3. [blocking] `repr(Request(...))` includes the entire body (`body=b'SECRETBODY'`), and `str`-formatting a request in a log line or error message would copy request content into logs. Nothing in R-01 logs a request, so there is no live leak, but it is a design trap for R-02 (logging). Suggested fix: `field(repr=False)` on `body` (and consider `headers`/`query`), or a custom `__repr__`. Test: `sec6_request_repr_does_not_contain_body`. If the pm and owner prefer to accept this for R-01 and enforce it in R-02, that is their decision to record.
4. [non-blocking] A generator passed to `Headers(...)` that raises its own exception (for example `RuntimeError`) propagates that exception unchanged, rather than `TypeError`/`ValueError`. The text comes from the caller's own code, nothing from the request is added, and the spec does not cover iterator failures. The proxy should build `Headers` from a list.
5. [non-blocking] `Headers.__repr__` is the default object repr (cosmetic, helps debugging less but exposes nothing).

## Fix round 1

Functional: PASS
Security: PASS
Verdict: PASS

Commands (scratch/.venv): `ruff check .` clean; `ruff format --check .` 27 files formatted; `pytest` 185 passed, 1 skipped (the 6 round 1 finding tests now pass). Scratch probes `probe002.py` and `probe002b.py` re-run against the new code.

| Finding | Status | Evidence |
|---|---|---|
| 1. `str` subclass bypasses validation | fixed | Subclass refused with `TypeError` (message does not contain the value) for method, path, query, client_ip, header name and header value. Lookups (`get`, `get_all`, `in`) with a subclass overriding `translate`, `lower` and `__hash__` still fold with `str.translate` and return plain results; no exception. |
| 2. Rule id subclass controls verdict repr | fixed | Subclass overriding `__str__`, `__repr__`, `__len__`, `__bool__` or raising in `__str__`: verdict holds an exact `str` (`rule_id='R'`, type `str`), including on fail-closed verdicts. |
| 3. `repr(Request)` prints the body | fixed | `repr` omits `body`; `repr(Headers)` is `Headers(<2 pairs>)`. Equality and hash still include the body (`body=b"a"` vs `b"b"` differ; equal bodies are equal). R-02 should still avoid logging `query`, `path` and header values unmasked; that is R-02 scope. |
| 4. Generator exception from `Headers(...)` | fixed for `Exception` | `RuntimeError` and `MemoryError` from the iterable become a fixed-message `TypeError` with no cause and no text. |
| 5. `Headers.__repr__` | fixed | Shows the pair count only. |

New findings:
- [non-blocking] A non-`Exception` `BaseException` raised by the caller's iterable (`GeneratorExit`, a custom subclass) propagates out of `Headers(...)` unchanged. `KeyboardInterrupt` and `SystemExit` propagating is intended. The engine's `evaluate` is unaffected (it does not build headers), and nothing from the request is added to the text; only the caller's own exception surfaces. The proxy (R-05) should build `Headers` from a list.

Security checklist after the fix: hostile input pass (probes unchanged: huge values about 15 ms, hostile results and rules fail closed); secrets pass; data exposure pass; injection pass (CR/LF guard cannot be overridden by subclasses); network surface n/a; dependencies pass (none added); clean repository pass; project-specific pass (no regex in `src/`, fail closed, no I/O imports).
