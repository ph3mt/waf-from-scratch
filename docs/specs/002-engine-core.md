# 002: Engine core

Status: accepted
Roadmap item: R-01

## Problem
The WAF needs a pure decision core before any rule, log or proxy exists. Today the package
has no request type and no `evaluate` function. This item adds:

- a request object that holds one HTTP request as validated, immutable data (method, path,
  query string, headers, body, client IP);
- a minimal in-code rule protocol;
- `evaluate(request, rules) -> verdict`, which blocks on the first matching rule and fails
  closed on any internal error.

"Normalised" in the roadmap means structured and validated, not decoded: the request keeps
the raw path and query exactly as given. Percent-decoding, case folding and path
normalisation are R-06. The engine does no I/O and no network access.

## Scope
- `src/waf_from_scratch/request.py` (new), with:
  - `Request`: frozen dataclass with fields `method`, `path`, `query`, `headers`, `body`,
    `client_ip`, in this order.
  - `Headers`: immutable, ordered collection of `(name, value)` pairs.
- `src/waf_from_scratch/engine.py` (new), with:
  - `Action`: enum with members `ALLOW` (value `"allow"`) and `BLOCK` (value `"block"`).
  - `Verdict`: frozen dataclass with fields `action`, `rule_id`, `score`, `fail_closed`, in
    this order.
  - `Rule`: `typing.Protocol` documenting the rule shape (see below). The engine checks the
    attributes itself at evaluation time; it does not rely on `isinstance` with the protocol.
  - `evaluate(request, rules) -> Verdict`.
- Acceptance tests: `tests/acceptance/test_002_engine_core.py` (new), written by the tester,
  one or more tests per AC and SEC criterion (same convention as
  `tests/acceptance/test_001_project_bootstrap.py`).
- Unit tests under `tests/`: at the developer's discretion; file names are not fixed here.
- `src/waf_from_scratch/__init__.py` stays unchanged (`__version__ = "0.1.0.dev0"`).

### Request object

`Request(method, path, query, headers, body, client_ip)`: all six arguments are required.

- `method`: `str`, non-empty, made only of token characters (ASCII letters, digits and
  `!#$%&'*+-.^_`|~`). Stored as given (not upper-cased).
- `path`: `str`, non-empty, with no CR, LF or space. Stored raw (no decoding).
- `query`: `str` after the `?`, may be empty, with no CR, LF or space. Stored raw. The
  leading `?` is not part of it.
- `headers`: must be an instance of `Headers`.
- `body`: must be an instance of `bytes` (not `bytearray`, not `str`). No size limit here;
  size limits belong to the proxy (R-05).
- `client_ip`: `str` accepted by `ipaddress.ip_address` (IPv4 or IPv6). Stored as given.

Validation: a wrong type raises `TypeError`; a right type with an invalid value raises
`ValueError`. Nothing else is raised for bad input. The message must not contain the rejected
value.

Only exact `str` and exact `bytes` values are accepted. A subclass is refused with `TypeError`,
because a subclass can override the methods the checks rely on and so hide content from them.
`repr(Request)` omits `body`, so a request printed into an error message or log line does not
copy its body. Equality and hashing still include the body.

### Headers

`Headers(pairs=())` takes an iterable of `(name, value)` pairs, both `str`.

- Name: non-empty, ASCII token characters only (same set as `method`). Otherwise `ValueError`.
- Value: `str` with no CR and no LF. Other characters (including NUL and non-ASCII) are kept
  for later rules to inspect. Otherwise `ValueError`.
- Each element must be a tuple of exactly two exact `str` values. Otherwise `TypeError`. A
  `str` subclass as name or value is refused with `TypeError`, as for `Request`.
- If iterating `pairs` raises an `Exception`, `Headers` raises `TypeError` with a fixed message
  and no chained cause. Any other `BaseException` from the iterable propagates unchanged.
- Repeated names are kept, in order.
- Lookups are case-insensitive for ASCII letters only:
  - `get(name) -> str | None`: value of the first pair with that name, or `None`.
  - `get_all(name) -> tuple[str, ...]`: all values with that name in original order, or `()`.
  - `items() -> tuple[tuple[str, str], ...]`: all pairs in original order and original casing.
  - `name in headers`: `True` if any pair has that name.
  - `len(headers)`: number of pairs.
- A non-`str` name in `get`, `get_all` or `in` raises `TypeError`.
- No method changes a `Headers` object. Equality is by value (same pairs in the same order).
  `repr(Headers)` shows the pair count only.

`Request` and `Headers` are hashable and compare by value.

Python cannot stop code that reaches into private attributes. Immutability means no public
way to change the data; it is not a sandbox.

### Rule protocol

A rule is any object with these attributes:

- `id`: `str`, non-empty. Uniqueness is not checked here (R-03 checks it when loading).
- `score`: `int`, not `bool`, `>= 0`. Used in the verdict; the sum comes in R-11.
- `match`: a callable taking one `Request` and returning a `bool`.

### Evaluation order and policy

`evaluate(request, rules)` runs in this order:

1. If `request` is not a `Request`, fail closed.
2. If `rules` is not a `list` or a `tuple`, fail closed. (A one-shot iterator, a set, a str
   or a dict is refused.)
3. Validate every rule's `id`, `score` and `match` attributes, in list order, before any
   `match` is called. The first invalid rule causes a fail-closed verdict. A broken rule set
   therefore blocks every request, regardless of content.
4. For each rule, in list order, call `match(request)` with the same request object:
   - result `True`: return block with that rule's id and score;
   - result `False`: go to the next rule;
   - any other result: fail closed.
5. If no rule matched: allow.

Block on first match: later rules are not called. The score on allow is `0`. A block by rule
has the score of that rule.

### Verdict

- Allow: `Verdict(Action.ALLOW, rule_id=None, score=0, fail_closed=False)`.
- Block by rule: `Verdict(Action.BLOCK, rule_id=<id>, score=<rule score>, fail_closed=False)`.
- Fail-closed block: `Verdict(Action.BLOCK, rule_id=<id>, score=0, fail_closed=True)`, where
  `<id>` is the id of the rule being processed when the failure happened, if that id is a
  non-empty `str`; otherwise `None`. For a failure not tied to a rule (bad request, bad
  `rules` argument), `rule_id` is `None`.

The verdict has no field for exception text, message, traceback or a request value. `rule_id`
is always an exact `str`: a rule id that is a `str` subclass is copied to a plain `str`, so the
rule cannot control `repr(verdict)`.

### Fail-closed rule

Any exception escaping the checks above (including any `BaseException` except the two named
below) produces the fail-closed verdict and is not re-raised. `KeyboardInterrupt` and
`SystemExit` are re-raised unchanged.

Reason: a request error is not a reason to stop the process. Ctrl-C and `sys.exit()` must
still work. Any other `BaseException` raised by a rule, including `MemoryError`,
`RecursionError` or a custom subclass from a library, is an internal error. The engine
decides block for it itself, rather than leaving the caller to guess what an unknown
exception means.

Error details (exception class, traceback, message) belong to the structured logger of R-02,
which must mask and truncate them. In this item the engine writes nothing, so details are
discarded. R-02 may later pass them to the logger; this item does not implement that.

### Out of scope

- TOML rule loading and rule-file validation (R-03).
- JSON logging and masking (R-02), and any output of exception details.
- The HTTP proxy, status codes 403, 413, 431, 504, request ids (R-05).
- Percent-decoding, case folding, Unicode normalisation, path normalisation (R-06).
- Body parsing (form, JSON) and cookie parsing (R-08).
- Signature rules and regular expressions (R-09, R-10).
- Score sums and thresholds (R-11), rate limiting (R-12), exceptions (R-13), detect-only (R-14).
- Size limits on body and headers (R-05). The engine accepts any size (see SEC-12).
- Timeouts on rules. A rule that never returns hangs `evaluate`; the engine cannot preempt
  Python code. Regular-expression safety is checked in R-09.
- Thread-safety guarantees beyond "no shared state" (see SEC-11).
- Type checking (mypy), coverage tooling and new dependencies.

## Acceptance criteria

### Functional
- **AC-1**: `Request(method="GET", path="/index.html", query="a=1", headers=Headers([("Host", "example.com")]), body=b"hello", client_ip="192.0.2.10")` returns an object where `method == "GET"`, `path == "/index.html"`, `query == "a=1"`, `headers.get("host") == "example.com"`, `body == b"hello"` and `client_ip == "192.0.2.10"`. The same call with `query=""`, `body=b""` and `client_ip="2001:db8::1"` also succeeds.
- **AC-2**: For a `Request` built as in AC-1, `request.path = "/x"` raises `AttributeError`. The public (non-underscore) attribute names of `Headers` are a subset of `{"get", "get_all", "items"}`. Two `Request` objects built with equal arguments are equal and have equal hashes.
- **AC-3**: For `h = Headers([("Content-Type", "text/plain")])`: `h.get("content-type") == "text/plain"`, `h.get("CONTENT-TYPE") == "text/plain"`, `"cOnTeNt-TyPe" in h` is `True`, `h.get("X-Absent") is None`, and `h.get_all("X-Absent") == ()`.
- **AC-4**: For `h = Headers([("Set-Cookie", "a=1"), ("X-Id", "7"), ("set-cookie", "b=2")])`: `h.get_all("SET-COOKIE") == ("a=1", "b=2")`, `h.get("Set-Cookie") == "a=1"`, `h.items() == (("Set-Cookie", "a=1"), ("X-Id", "7"), ("set-cookie", "b=2"))` and `len(h) == 3`.
- **AC-5**: `evaluate(request, [])` and `evaluate(request, ())` both return `Verdict(Action.ALLOW, None, 0, False)`. The request is any valid `Request`.
- **AC-6**: With rules `[FakeRule("R-a", 5, lambda r: False), FakeRule("R-b", 9, lambda r: False)]`, `evaluate` returns `Verdict(Action.ALLOW, None, 0, False)`.
- **AC-7**: With rule `FakeRule("R-admin", 7, lambda r: r.path.startswith("/admin"))` and a request with `path="/admin/users"`, `evaluate` returns `Verdict(Action.BLOCK, "R-admin", 7, False)`. With `path="/home"` it returns the allow verdict of AC-5.
- **AC-8**: With rules `[A("R-1", 3, match=False), B("R-2", 5, match=True), C("R-3", 9, match=True)]`, where each `match` records its call, `evaluate` returns `Verdict(Action.BLOCK, "R-2", 5, False)`; `A` and `B` were each called once, and `C` was never called. Reversing the list to `[C, B, A]` returns `"R-3"` with score 9.
- **AC-9**: The `match` callable receives the same object that was passed to `evaluate`: inside `match`, `r is request` is `True`.
- **AC-10**: A rule `FakeRule("R-scanner", 4, lambda r: r.headers.get("User-Agent") == "scanner/1.0")` blocks a request with the header pair `("user-agent", "scanner/1.0")` (returns `Verdict(Action.BLOCK, "R-scanner", 4, False)`) and allows a request with `("User-Agent", "curl/8.0")`.
- **AC-11**: The `Verdict` dataclass has exactly the fields `action`, `rule_id`, `score`, `fail_closed`, in that order, and is frozen (assignment raises `AttributeError`). `{member.value for member in Action} == {"allow", "block"}`.
- **AC-12**: Existing behaviour is unchanged: `import waf_from_scratch` gives `__version__ == "0.1.0.dev0"`; `tests/test_bootstrap.py` passes; `pyproject.toml` still has an empty `[project] dependencies`; `pytest`, `ruff check .` and `ruff format --check .` exit 0.

### Security
- **SEC-1**: A rule whose `match` raises `RuntimeError`, `ValueError`, `KeyError`, `RecursionError` or `MemoryError` (parametrised) yields `Verdict(Action.BLOCK, "R-bad", 0, True)`. `evaluate` returns normally. This holds whether the broken rule is first in the list or after a non-matching rule, and any rule after the broken one is not called.
- **SEC-2**: A `match` that raises a custom `class Boom(BaseException)` yields the fail-closed verdict of SEC-1. A `match` that raises `KeyboardInterrupt` makes `evaluate` raise `KeyboardInterrupt`. A `match` that raises `SystemExit(3)` makes `evaluate` raise `SystemExit` with `.code == 3`.
- **SEC-3**: Each of the following rule definitions, placed after a valid rule `FakeRule("R-ok", 1, lambda r: True)` (which must not be called), yields a fail-closed verdict (`fail_closed is True`, `action is Action.BLOCK`, `score == 0`), and `evaluate` does not raise:
  - no `score` attribute; `score=True`; `score=-1`; `score="5"`; `score=5.0`;
  - `id=""` and `id=42` (for these `rule_id` is `None`);
  - `match=None` (not callable);
  - an `id` attribute whose access raises `RuntimeError` (`rule_id` is `None`).
  For a broken `score` with a valid id `"R-broken"` the verdict has `rule_id == "R-broken"`. The valid rule `R-ok` is never called.
- **SEC-4**: A rule whose `match` returns, for each of `None`, `0`, `1`, `""`, `"yes"`, `[]`, `object()` and `re.search("a", "a")` (a `Match` object), yields `Verdict(Action.BLOCK, "R-x", 0, True)`. A `match` returning `False` (and `True`) is accepted as in AC-6 and AC-7.
- **SEC-5**: Each malformed argument pair below returns `fail_closed is True` with `action is Action.BLOCK` and does not raise: `request` set to `None`, `"GET /"`, a `dict`, and a `SimpleNamespace` carrying the six attributes of a `Request`; `rules` set to `None`, `"R-1"`, `iter([rule])` (one-shot iterator), `{rule}` (set, where `rule` is a hashable rule object such as an instance of a frozen dataclass; a `SimpleNamespace` is unhashable and cannot go in a set) and `[42]`; `rules=[None]`.
- **SEC-6**: With a rule that raises `RuntimeError("TOPSECRET-7f3a")`, neither `repr(verdict)` nor `str(verdict)` contains `"TOPSECRET-7f3a"`; every field value is `None`, `str`, `int`, `bool` or an `Action` member (never an exception or traceback object). A rule whose `id` is a `str` subclass with a custom `__repr__` returning `"TOPSECRET-7f3a"` leaves that marker out of `repr(verdict)` and `str(verdict)`, including on a fail-closed verdict. `repr(Request)` built with `body=b"TOPSECRET-7f3a"` does not contain the marker.
- **SEC-7**: With the rule of SEC-6, and with `caplog.set_level(logging.DEBUG)` active, `evaluate` writes nothing to stdout or stderr (`capsys` output empty) and creates no `caplog` record at any level.
- **SEC-8**: Constructing invalid objects raises only the documented exception class and does not echo the bad value:
  - `TypeError` for `Request(method=b"GET", ...)`, `body="text"`, `headers=[("Host", "example.com")]` (a list, not `Headers`), `client_ip=None`, and `Headers([("a", "b", "c")])` or `Headers([(1, "b")])`;
  - `ValueError` for `method` values `""`, `"GE T"` and `"GET\r\n"`; `path` values `""`, `"/a b"` and `"/a\nHost: x"`; `query="a\r\nb"`; `client_ip` values `"999.1.1.1"`, `"example.com"` and `""`; header names `""`, `"Bad Name"`, `"Hôst"` and `"X:Y"`; header values `"a\r\nSet-Cookie: x"` and `"a\nb"`.
  Each such exception is an instance of `TypeError` or `ValueError` only (not `AttributeError`, not a bare `Exception`). When the bad value is `"bad-TOPSECRET-7f3a\r\n"`, `"TOPSECRET-7f3a"` is not in `str(exc)`.
  A `str` subclass in place of `method`, `path`, `query`, `client_ip`, a header name or a header value (for example one whose `__iter__` and `__contains__` hide a CR/LF) is refused with `TypeError`, and the subclass value is never stored.
- **SEC-9**: The engine is pure and offline. (a) With `socket.socket` replaced by a function that raises `AssertionError` and `builtins.open` replaced by one that raises `AssertionError`, `evaluate` still returns the correct verdict for one matching and one non-matching request. (b) In a fresh interpreter (`sys.executable -I -c ...`), importing `waf_from_scratch.engine` and `waf_from_scratch.request` leaves none of `socket`, `ssl`, `http`, `urllib`, `asyncio` and `subprocess` in `sys.modules`.
- **SEC-10**: `evaluate` does not change its inputs. After a call with a rule list and a request, the list has the same length and the same objects in the same order (identity check), and the request equals a `Request` built again with the same arguments. A rule whose `match` tries `setattr(r, "path", "/x")` makes `evaluate` return the fail-closed verdict, and `request.path` is still the original value.
- **SEC-11**: `evaluate` is deterministic and keeps no state between calls. 100 calls with the same request and rules return equal `Verdict` objects. The sequence "request A (blocked), request B (allowed), request A" returns the same block verdict for A both times.
- **SEC-12**: Large inputs do not crash and finish in time. (a) A `Request` with a 10 MB body (`b"A" * 10_000_000`), a 1 MB path and a `Headers` with 10 000 distinct pairs plus 5 000 pairs named `X-Repeat` is built without error. (b) A rule `lambda r: len(r.body) > 1_000_000` returns `Verdict(Action.BLOCK, "R-size", 1, False)` for that request. (c) 10 000 non-matching rules return the allow verdict for a small request. Each `evaluate` call finishes within 10 seconds of wall-clock time on the test machine (a generous bound; the test is about no crash and no quadratic blow-up, not speed).

### Security checklist mapping

Each item of the design's "Security checklist" is covered by the SEC criteria below or marked
not applicable to R-01.

1. **WAF robustness**: SEC-1, SEC-2 (no crash on rule failure), SEC-5 (malformed arguments),
   SEC-8 (malformed objects refused cleanly), SEC-12 (large inputs).
2. **Evasion through encoding**: not applicable to R-01. Raw values are stored without
   decoding; detection of encoded variants is R-06 and R-09.
3. **ReDoS**: no rule regular expression exists in R-01. If the developer uses a regular
   expression for the token, CR/LF or space checks in `Request` and `Headers`, it must run in
   time linear in the input length; the 1 MB path in SEC-12 checks that.
4. **Fail closed**: SEC-1, SEC-2, SEC-3, SEC-4, SEC-5, SEC-10.
5. **Request smuggling and ambiguity**: not applicable to R-01. Framing (Content-Length versus
   Transfer-Encoding, duplicates) is refused by the proxy before a `Request` is built (R-05).
   The CR/LF refusal of SEC-8 is a partial guard against header injection only.
6. **Bind address**: not applicable to R-01. Proxy and lab binding are R-04 and R-05.
7. **Logs**: SEC-6 and SEC-7 (no exception text in the verdict and no output or log records);
   SEC-8 (rejected values are not echoed). Masking of headers and truncation of values in
   log lines belong to R-02.

## Test data
All values are synthetic:
- Client IPs: `192.0.2.10` (IPv4), `2001:db8::1` (IPv6), `198.51.100.7`.
- Hosts and URLs: `example.com`, `/index.html`, `/admin/users`, `/home`.
- Header pairs: `("Host", "example.com")`, `("User-Agent", "scanner/1.0")`, `("User-Agent", "curl/8.0")`.
- Secret marker used only to check that it does not leak: `TOPSECRET-7f3a` (fictional).
- Rules: a test-only dataclass `FakeRule(id: str, score: int, match: Callable[[Request], bool])`
  defined in `tests/acceptance/test_002_engine_core.py` (or a `tests/acceptance/conftest.py`).
  Some tests need a broken rule; they build it with `SimpleNamespace` or a small class. No rule
  is loaded from a file.
- Large inputs (10 MB body, 10 000 headers, 10 000 rules) are generated inside the test, never
  stored in the repository.
- No network, no real hosts, no files other than pytest's `tmp_path` (not needed by these
  tests, so none is used).

## Open questions
None that change scope. The points above are decided in this spec.
