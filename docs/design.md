# Design decisions

Owned by the human owner. The pm reads this file before writing or updating the roadmap;
agents never edit it.

## Product

`waf-from-scratch` is an educational web application firewall, built one technique at a time
so that anyone can see how a WAF works and why each piece exists. It is **not for
production**: the README says so in its first lines and points to mature open source WAFs
(OWASP Coraza, ModSecurity with the OWASP Core Rule Set) for real use.

What sets it apart from other small educational WAFs: every milestone adds one documented
detection technique, every behaviour has acceptance tests, and a corpus of synthetic good and
bad requests measures false positives and false negatives at every step.

Users: developers and security learners who want to understand WAF internals, and the owner,
who also uses the project to learn how to work with Claude Code agents.

Main flow: a client sends an HTTP request to the WAF proxy; the proxy turns it into a
normalised request object; the engine evaluates the rules and returns a verdict (allow or
block, with the matching rule and a score); allowed requests are forwarded to the upstream
application, blocked ones get an error response with a request id; every decision is logged.

Architecture: a pure **engine** (a library function: request in, verdict out, no network) and
a thin **reverse proxy** adapter on top. The engine is tested offline without sockets; the
proxy is tested end to end against the lab target application on `127.0.0.1`.

Priorities, in order: security of the WAF itself; correctness of detection (measured false
positives and negatives); clarity of the code for learners; features.

## Ground rules

- **Language:** Python 3.11 or newer. CI runs Python 3.11 and 3.13.
- **Runtime dependencies:** standard library only (`http.server`, `http.client`,
  `urllib`, `tomllib`, `logging`, `json`, `re`, ...). No runtime dependency without an owner
  decision recorded here.
- **Development dependencies:** `pytest` for tests, `ruff` for lint. Nothing else unless a
  spec justifies it.
- **Rules format:** TOML, read with `tomllib`.
- **Platforms:** Linux, macOS and Windows; CI on all three.
- **Licence:** MIT.
- **Local only:** the proxy and the lab target bind to `127.0.0.1` by default. Binding to
  another address requires an explicit option and prints a warning. The README tells users
  never to expose it to the internet.
- **HTTP only:** no TLS (see Later).
- **Fail closed:** if the engine raises an error while evaluating a request (broken rule,
  unexpected encoding, anything), the request is blocked with 403, the error is logged, and
  the client never sees a traceback or internal details.
- **Request limits:** configurable, with safe defaults: body at most 1 MB (413 if larger),
  headers at most 8 KB in total (431 if larger), a timeout towards the upstream (504 on
  timeout). Requests over a limit never reach the upstream.
- **Block response:** 403 with a short generic body that includes a request id; the same id
  appears in the log.
- **Logging:** structured JSON lines with timestamp, request id, client IP, method, path,
  verdict, matching rule ids and score. Never log the values of `Authorization`, `Cookie`,
  `Set-Cookie` or `Proxy-Authorization`; never log full bodies, at most a truncated excerpt
  (200 characters) of the value that triggered a rule.
- **Lab target:** a deliberately vulnerable demo application lives in `lab/` (standard library
  only, SQLite in memory, reflected XSS, SQL injection). It is never imported by the WAF
  package, binds only to `127.0.0.1`, and its README says it is intentionally vulnerable.
- **Synthetic data only** in rules, corpus, tests and examples: `example.com` domains,
  documentation IP ranges (192.0.2.0/24, 198.51.100.0/24, 203.0.113.0/24, 2001:db8::/32).
- **Learning notes:** every pull request opened by `/feature` includes a "What you learn
  here" section that explains, in a few plain paragraphs, the WAF technique the change
  introduces and its known limits.

## Security checklist

On every verification the tester also checks:

1. **WAF robustness:** malformed, truncated, huge or slow requests do not crash, hang or
   exhaust memory of the WAF itself; limits from the ground rules are enforced.
2. **Evasion through encoding:** detection still works with double URL encoding, mixed case,
   Unicode variants, overlong or invalid UTF-8, null bytes, and parameters split or repeated.
3. **ReDoS:** every regular expression in the rules and the code is checked against
   catastrophic backtracking with crafted input; evaluation of one request stays bounded in
   time.
4. **Fail closed:** an engine error blocks the request (403) and never forwards it.
5. **Request smuggling and ambiguity:** requests with both `Content-Length` and
   `Transfer-Encoding`, duplicated or conflicting `Content-Length`, or ambiguous header
   framing are refused, not forwarded.
6. **Bind address:** proxy and lab target default to `127.0.0.1`.
7. **Logs:** sensitive headers masked, bodies truncated as in the ground rules, no secrets
   or full payloads in log lines.

## Milestone 0.1: foundations

- R-00 bootstrap: package layout, pytest, ruff, CI on Linux, macOS and Windows with Python
  3.11 and 3.13, MIT licence, one trivial test.
- Engine core: a normalised request object and an `evaluate(request, rules) -> verdict`
  function, pure and offline.
- Reverse proxy: forwards allowed requests to one configured upstream, applies the request
  limits, returns 403 with a request id on block, fails closed.
- Lab target application in `lab/`.
- First rules, loaded from TOML: block by client IP or CIDR, by path (exact and prefix), by
  HTTP method, by header presence or value.
- Structured JSON logging with masking.

## Milestone 0.2: attack detection

- Normalisation before matching: repeated URL decoding up to a fixed depth, case folding,
  Unicode normalisation, null byte handling, path normalisation (`..`, `//`, backslashes).
- Signature rules (regular expressions) for SQL injection, XSS, path traversal and command
  injection, applied to query string, form and JSON body, headers and cookies.
- Corpus of synthetic good and bad requests with a command that reports false positives and
  false negatives per rule.

## Milestone 0.3: mature engine

- Anomaly scoring: each rule adds a score; the request is blocked when the total reaches a
  configurable threshold (the model used by the OWASP Core Rule Set).
- Detect-only mode: evaluate and log, never block. Until this milestone the WAF always
  blocks.
- Rate limiting per client IP.
- Exceptions: disable a rule globally or for a path or parameter, to handle false positives.

## Later

- TLS termination.
- Compatibility with a subset of the ModSecurity SecLang language and the OWASP Core Rule Set.
- A Go version of the engine.
- Machine learning based detection.
