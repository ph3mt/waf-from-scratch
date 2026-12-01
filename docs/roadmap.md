# Roadmap

Status: approved (2026-12-01)
Current milestone: 0.1

## Vision
In six months, `waf-from-scratch` is a small, readable, local-only Python WAF (reverse proxy
plus pure engine) that teaches one detection technique per milestone: access rules, then
normalisation and signatures, then anomaly scoring. Every behaviour has acceptance tests and a
synthetic corpus measures false positives and negatives. It is for developers and security
learners, not for production use.

## Milestone 0.1: foundations
Goal: a working, fail-closed reverse proxy that enforces simple TOML access rules, with limits and masked JSON logs, in front of a lab target.
Exit criteria:
- CI is green on Linux, macOS and Windows with Python 3.11 and 3.13 (pytest and ruff).
- `evaluate(request, rules)` is pure, offline, and returns allow or block with rule id and score.
- End-to-end tests against the lab target on `127.0.0.1` show: allowed request forwarded, blocked request gets 403 with a request id that appears in the log, body over 1 MB gets 413, headers over 8 KB get 431, upstream timeout gets 504, engine error gets 403.
- Requests with both `Content-Length` and `Transfer-Encoding`, or conflicting `Content-Length`, are refused and never reach the upstream.
- Logs never contain `Authorization`, `Cookie`, `Set-Cookie` or `Proxy-Authorization` values, nor full bodies.
- Proxy and lab bind to `127.0.0.1` by default; another address needs an explicit option and prints a warning.

| # | Item | Why | Type | Status |
|---|------|-----|------|--------|
| R-00 | Project bootstrap: package layout, pytest, ruff, CI (3 OS, Python 3.11 and 3.13), MIT licence, `CLAUDE.md` commands, one trivial test | Everything else depends on it | quality | in progress |
| R-01 | Engine core: normalised request object, `evaluate(request, rules) -> verdict`, fail closed on any internal error | Security of the WAF itself; the engine is the base of all detection | security | todo |
| R-02 | Structured JSON logging with masking of sensitive headers and truncation of values to 200 characters | Privacy of logged data must exist before any traffic flows | security | todo |
| R-03 | TOML rules: block by client IP or CIDR, path (exact and prefix), HTTP method, header presence or value; invalid rule files are refused at load | First detection technique; rule loading is untrusted input | feature | todo |
| R-04 | Lab target in `lab/`: vulnerable demo app (reflected XSS, SQL injection, in-memory SQLite), `127.0.0.1` only | Needed as upstream for proxy end-to-end tests and later detection tests | quality | todo |
| R-05 | Reverse proxy: forward to one upstream, request limits (413, 431, 504), refuse ambiguous framing, 403 with request id, local-only bind with warning option | Delivers the main flow; limits and smuggling refusal are security requirements | security | todo |

## Milestone 0.2: attack detection
Goal: detect SQL injection, XSS, path traversal and command injection after normalisation, and measure how well.
Exit criteria:
- A documented command runs the synthetic corpus and prints false positives and false negatives per rule.
- Encoded variants (double URL encoding, mixed case, Unicode variants, invalid UTF-8, null bytes, split or repeated parameters) are detected in tests.
- Every regular expression has a test showing bounded evaluation time on crafted input.
- Signature rules inspect query string, form and JSON body, headers and cookies.

| # | Item | Why | Type | Status |
|---|------|-----|------|--------|
| R-06 | Normalisation: repeated URL decoding to a fixed depth, case folding, Unicode normalisation, null bytes, path normalisation (`..`, `//`, backslashes) | Without it every signature is evaded by encoding | security | todo |
| R-07 | Corpus of synthetic good and bad requests plus a report command (false positives and negatives per rule) | Measure before writing signatures, as the design requires | quality | todo |
| R-08 | Request inspection targets: query string, form body, JSON body, headers and cookies exposed to rules, with body limits respected and malformed bodies handled cleanly | Signatures need defined inputs; hostile bodies are untrusted | security | todo |
| R-09 | Signature rules for SQL injection and XSS, with ReDoS tests | First attack signatures | security | todo |
| R-10 | Signature rules for path traversal and command injection, with ReDoS tests | Completes the 0.2 attack set | security | todo |

## Milestone 0.3: mature engine
Goal: move from block-on-first-match to anomaly scoring, with safe ways to tune and observe.
Exit criteria:
- A request is blocked when the summed rule score reaches a configurable threshold, with tests at threshold minus one, equal and above.
- Detect-only mode logs verdicts and never blocks; the default stays blocking.
- Rate limiting per client IP is bounded in memory under many distinct IPs.
- Rules can be disabled globally, per path or per parameter, and the corpus report shows the effect.

| # | Item | Why | Type | Status |
|---|------|-----|------|--------|
| R-11 | Anomaly scoring with configurable threshold | Model used by the OWASP Core Rule Set; reduces false positives | feature | todo |
| R-12 | Rate limiting per client IP with bounded memory, 429 on excess | Availability of the WAF itself; bounded state is a security property | security | todo |
| R-13 | Exceptions: disable a rule globally or for a path or parameter | Handle false positives without weakening other rules | feature | todo |
| R-14 | Detect-only mode: evaluate and log, never block | Safe rollout of rules; shipped last so the WAF blocks by default until then | feature | todo |

## Accepted risks
None yet. Only the owner adds entries, with date.

## Not planned
- TLS termination, ModSecurity SecLang and Core Rule Set compatibility, a Go engine, machine learning detection: listed under "Later" in `docs/design.md`, not scheduled.
