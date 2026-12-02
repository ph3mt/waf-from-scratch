"""Acceptance tests for spec 002: engine core (black box, from the spec only).

The modules under test are imported inside the tests, so a missing module makes each test
fail with ModuleNotFoundError instead of breaking collection.
"""

from __future__ import annotations

import builtins
import dataclasses
import importlib
import json
import re
import socket
import subprocess
import sys
import time
import tomllib
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
SECRET = "TOPSECRET-7f3a"
LIMIT = 10.0


def req_mod():
    return importlib.import_module("waf_from_scratch.request")


def eng_mod():
    return importlib.import_module("waf_from_scratch.engine")


@dataclass
class FakeRule:
    id: str
    score: int
    match: Callable


@dataclass(frozen=True)
class FakeRuleHashable:
    id: str
    score: int
    match: Callable


def make_request(**over):
    m = req_mod()
    args = {
        "method": "GET",
        "path": "/index.html",
        "query": "a=1",
        "headers": m.Headers([("Host", "example.com")]),
        "body": b"hello",
        "client_ip": "192.0.2.10",
    }
    args.update(over)
    return m.Request(**args)


def raiser(exc):
    def match(r):
        raise exc

    return match


def allow():
    return eng_mod().Verdict(eng_mod().Action.ALLOW, None, 0, False)


def block(rule_id, score):
    return eng_mod().Verdict(eng_mod().Action.BLOCK, rule_id, score, False)


def closed(rule_id=None):
    return eng_mod().Verdict(eng_mod().Action.BLOCK, rule_id, 0, True)


def is_closed(v):
    return v.fail_closed is True and v.action is eng_mod().Action.BLOCK and v.score == 0


# ---------------------------------------------------------------- AC-1


def test_ac1_request_fields():
    """AC-1: Request holds the six fields as given."""
    r = make_request()
    assert (r.method, r.path, r.query, r.body, r.client_ip) == (
        "GET",
        "/index.html",
        "a=1",
        b"hello",
        "192.0.2.10",
    )
    assert r.headers.get("host") == "example.com"


def test_ac1_empty_query_body_ipv6():
    """AC-1: empty query and body and an IPv6 address are accepted."""
    r = make_request(query="", body=b"", client_ip="2001:db8::1")
    assert r.query == "" and r.body == b"" and r.client_ip == "2001:db8::1"


def test_ac1_edge_raw_values_and_field_order():
    """AC-1 edge: raw path/query kept, method not upper-cased, field order, all required."""
    r = make_request(method="get", path="/a%2Fb/../c", query="x=%41&y")
    assert r.method == "get" and r.path == "/a%2Fb/../c" and r.query == "x=%41&y"
    names = [f.name for f in dataclasses.fields(req_mod().Request)]
    assert names == ["method", "path", "query", "headers", "body", "client_ip"]
    with pytest.raises(TypeError):
        req_mod().Request("GET", "/", "", req_mod().Headers())


# ---------------------------------------------------------------- AC-2


def test_ac2_request_immutable_and_hashable():
    """AC-2: assignment raises AttributeError; equal requests are equal with equal hashes."""
    r = make_request()
    with pytest.raises(AttributeError):
        r.path = "/x"
    assert r == make_request() and hash(r) == hash(make_request())
    assert r != make_request(path="/other")


def test_ac2_headers_public_api_subset():
    """AC-2: public attribute names of Headers are a subset of get/get_all/items."""
    h = req_mod().Headers([("A", "b")])
    public = {n for n in dir(h) if not n.startswith("_")}
    assert public <= {"get", "get_all", "items"}


def test_ac2_edge_headers_equality_hash_and_no_mutation():
    """AC-2 edge: Headers equal by value and order, hashable, no item assignment."""
    H = req_mod().Headers
    assert H([("A", "1"), ("B", "2")]) == H([("A", "1"), ("B", "2")])
    assert H([("A", "1"), ("B", "2")]) != H([("B", "2"), ("A", "1")])
    assert hash(H([("A", "1")])) == hash(H([("A", "1")]))
    h = H([("A", "1")])
    with pytest.raises(TypeError):
        h[0] = ("B", "2")
    pairs = [("A", "1")]
    h2 = H(pairs)
    pairs.append(("B", "2"))
    assert len(h2) == 1


# ---------------------------------------------------------------- AC-3


def test_ac3_case_insensitive_lookup():
    """AC-3: lookups ignore ASCII case; absent names give None / ()."""
    h = req_mod().Headers([("Content-Type", "text/plain")])
    assert h.get("content-type") == "text/plain"
    assert h.get("CONTENT-TYPE") == "text/plain"
    assert ("cOnTeNt-TyPe" in h) is True
    assert h.get("X-Absent") is None
    assert h.get_all("X-Absent") == ()
    assert ("X-Absent" in h) is False


def test_ac3_edge_ascii_only_folding_and_empty():
    """AC-3 edge: only ASCII letters fold; empty Headers; non-str lookups raise TypeError."""
    H = req_mod().Headers
    h = H([("X-Tag", "v")])
    assert h.get("x-tag") == "v"
    assert h.get("X-TAGK") is None
    empty = H()
    assert len(empty) == 0 and empty.items() == () and empty.get("a") is None
    for bad in (None, b"a", 1):
        with pytest.raises(TypeError):
            h.get(bad)
        with pytest.raises(TypeError):
            h.get_all(bad)
        with pytest.raises(TypeError):
            _ = bad in h


# ---------------------------------------------------------------- AC-4


def test_ac4_repeated_names_kept_in_order():
    """AC-4: repeated names are kept in order, items keep original casing."""
    h = req_mod().Headers([("Set-Cookie", "a=1"), ("X-Id", "7"), ("set-cookie", "b=2")])
    assert h.get_all("SET-COOKIE") == ("a=1", "b=2")
    assert h.get("Set-Cookie") == "a=1"
    assert h.items() == (("Set-Cookie", "a=1"), ("X-Id", "7"), ("set-cookie", "b=2"))
    assert len(h) == 3


def test_ac4_edge_return_types_and_odd_values():
    """AC-4 edge: tuple return types; NUL and non-ASCII values kept; generator input works."""
    H = req_mod().Headers
    h = H(p for p in [("A", "x\x00y"), ("a", "hôst")])
    assert isinstance(h.items(), tuple) and isinstance(h.get_all("a"), tuple)
    assert h.get_all("A") == ("x\x00y", "hôst")
    assert H([("A", "")]).get("a") == ""


# ---------------------------------------------------------------- AC-5


@pytest.mark.parametrize("rules", [[], ()])
def test_ac5_no_rules_allows(rules):
    """AC-5: evaluate with an empty list or tuple allows."""
    assert eng_mod().evaluate(make_request(), rules) == allow()


def test_ac5_edge_allow_verdict_shape():
    """AC-5 edge: allow verdict fields are exact; empty body/query request also allowed."""
    v = eng_mod().evaluate(make_request(query="", body=b""), [])
    assert v.action is eng_mod().Action.ALLOW and v.rule_id is None
    assert v.score == 0 and v.fail_closed is False


# ---------------------------------------------------------------- AC-6


def test_ac6_no_rule_matches_allows():
    """AC-6: rules that all return False allow."""
    rules = [FakeRule("R-a", 5, lambda r: False), FakeRule("R-b", 9, lambda r: False)]
    assert eng_mod().evaluate(make_request(), rules) == allow()


def test_ac6_edge_tuple_of_rules_and_score_zero_rule():
    """AC-6 edge: a tuple works; a zero-score matching rule still blocks with score 0."""
    e = eng_mod()
    assert e.evaluate(make_request(), (FakeRule("R-a", 5, lambda r: False),)) == allow()
    assert e.evaluate(make_request(), [FakeRule("R-z", 0, lambda r: True)]) == block("R-z", 0)


# ---------------------------------------------------------------- AC-7


def test_ac7_block_and_allow_by_path():
    """AC-7: matching rule blocks with its id and score; non-matching path allows."""
    rule = FakeRule("R-admin", 7, lambda r: r.path.startswith("/admin"))
    e = eng_mod()
    assert e.evaluate(make_request(path="/admin/users"), [rule]) == block("R-admin", 7)
    assert e.evaluate(make_request(path="/home"), [rule]) == allow()


def test_ac7_edge_no_decoding_before_match():
    """AC-7 edge: the rule sees the raw path (no percent-decoding, no case folding)."""
    rule = FakeRule("R-admin", 7, lambda r: r.path.startswith("/admin"))
    e = eng_mod()
    assert e.evaluate(make_request(path="/%61dmin/users"), [rule]) == allow()
    assert e.evaluate(make_request(path="/ADMIN/users"), [rule]) == allow()


# ---------------------------------------------------------------- AC-8


def test_ac8_first_match_wins_and_stops():
    """AC-8: block on first match; later rules not called; order matters."""
    calls = []

    def mk(i, s, res):
        def match(r):
            calls.append(i)
            return res

        return FakeRule(i, s, match)

    a, b, c = mk("R-1", 3, False), mk("R-2", 5, True), mk("R-3", 9, True)
    e = eng_mod()
    assert e.evaluate(make_request(), [a, b, c]) == block("R-2", 5)
    assert calls == ["R-1", "R-2"]
    calls.clear()
    assert e.evaluate(make_request(), [c, b, a]) == block("R-3", 9)
    assert calls == ["R-3"]


def test_ac8_edge_duplicate_ids_not_checked():
    """AC-8 edge: duplicate rule ids are accepted (uniqueness is R-03)."""
    rules = [FakeRule("R-d", 1, lambda r: False), FakeRule("R-d", 2, lambda r: True)]
    assert eng_mod().evaluate(make_request(), rules) == block("R-d", 2)


# ---------------------------------------------------------------- AC-9


def test_ac9_match_receives_same_object():
    """AC-9: match gets the very object passed to evaluate."""
    seen = []
    request = make_request()
    rule = FakeRule("R-id", 1, lambda r: seen.append(r) or False)
    eng_mod().evaluate(request, [rule, rule])
    assert len(seen) == 2 and all(s is request for s in seen)


# ---------------------------------------------------------------- AC-10


def test_ac10_header_match_case_insensitive():
    """AC-10: header lookup in a rule is case-insensitive on the name."""
    rule = FakeRule("R-scanner", 4, lambda r: r.headers.get("User-Agent") == "scanner/1.0")
    e = eng_mod()
    h = req_mod().Headers
    bad = make_request(headers=h([("user-agent", "scanner/1.0")]))
    good = make_request(headers=h([("User-Agent", "curl/8.0")]))
    assert e.evaluate(bad, [rule]) == block("R-scanner", 4)
    assert e.evaluate(good, [rule]) == allow()


def test_ac10_edge_value_is_case_sensitive_and_absent_header():
    """AC-10 edge: header value compare stays exact; a missing header does not crash."""
    rule = FakeRule("R-scanner", 4, lambda r: r.headers.get("User-Agent") == "scanner/1.0")
    e = eng_mod()
    h = req_mod().Headers
    assert e.evaluate(make_request(headers=h([("User-Agent", "SCANNER/1.0")])), [rule]) == allow()
    assert e.evaluate(make_request(headers=h()), [rule]) == allow()


# ---------------------------------------------------------------- AC-11


def test_ac11_verdict_fields_frozen_and_action_values():
    """AC-11: Verdict fields exactly in order, frozen; Action values allow/block."""
    e = eng_mod()
    assert [f.name for f in dataclasses.fields(e.Verdict)] == [
        "action",
        "rule_id",
        "score",
        "fail_closed",
    ]
    v = e.Verdict(e.Action.ALLOW, None, 0, False)
    with pytest.raises(AttributeError):
        v.score = 5
    assert {m.value for m in e.Action} == {"allow", "block"}
    assert e.Action.ALLOW.value == "allow" and e.Action.BLOCK.value == "block"


def test_ac11_edge_verdict_value_equality_and_hash():
    """AC-11 edge: Verdicts compare by value and hash; Rule is a Protocol."""
    import typing

    e = eng_mod()
    assert allow() == allow() and hash(allow()) == hash(allow())
    assert allow() != block("R", 1)
    assert typing.Protocol in e.Rule.__mro__


# ---------------------------------------------------------------- AC-12


def test_ac12_version_unchanged():
    """AC-12: version stays 0.1.0.dev0."""
    import waf_from_scratch

    assert waf_from_scratch.__version__ == "0.1.0.dev0"


def test_ac12_edge_no_runtime_dependencies_and_new_modules_exist():
    """AC-12 edge: dependencies still empty; both new modules exist in src."""
    with (ROOT / "pyproject.toml").open("rb") as fh:
        assert tomllib.load(fh)["project"].get("dependencies") == []
    assert (SRC / "waf_from_scratch" / "request.py").is_file()
    assert (SRC / "waf_from_scratch" / "engine.py").is_file()
    req_mod()
    eng_mod()


# ---------------------------------------------------------------- SEC-1


@pytest.mark.parametrize(
    "exc",
    [RuntimeError("x"), ValueError("x"), KeyError("x"), RecursionError("x"), MemoryError("x")],
    ids=["runtime", "value", "key", "recursion", "memory"],
)
@pytest.mark.parametrize("after_ok", [False, True])
def test_sec1_rule_exception_fails_closed(exc, after_ok):
    """SEC-1: a raising match yields fail-closed with the rule id; later rules not called."""
    called = []
    bad = FakeRule("R-bad", 3, raiser(exc))
    later = FakeRule("R-later", 1, lambda r: called.append(1) or True)
    rules = [bad, later]
    if after_ok:
        rules.insert(0, FakeRule("R-ok", 1, lambda r: False))
    assert eng_mod().evaluate(make_request(), rules) == closed("R-bad")
    assert called == []


def test_sec1_edge_exception_subclass_and_exception_in_last_rule():
    """SEC-1 edge: custom Exception subclass and failure in the last rule both fail closed."""

    class MyErr(Exception):
        pass

    rules = [FakeRule("R-a", 1, lambda r: False), FakeRule("R-bad", 1, raiser(MyErr("x")))]
    assert eng_mod().evaluate(make_request(), rules) == closed("R-bad")


# ---------------------------------------------------------------- SEC-2


def test_sec2_custom_baseexception_fails_closed():
    """SEC-2: a custom BaseException subclass fails closed."""

    class Boom(BaseException):
        pass

    v = eng_mod().evaluate(make_request(), [FakeRule("R-bad", 2, raiser(Boom()))])
    assert v == closed("R-bad")


def test_sec2_keyboardinterrupt_propagates():
    """SEC-2: KeyboardInterrupt is re-raised."""
    with pytest.raises(KeyboardInterrupt):
        eng_mod().evaluate(make_request(), [FakeRule("R-k", 1, raiser(KeyboardInterrupt()))])


def test_sec2_systemexit_propagates_with_code():
    """SEC-2: SystemExit is re-raised unchanged, code kept."""
    with pytest.raises(SystemExit) as info:
        eng_mod().evaluate(make_request(), [FakeRule("R-s", 1, raiser(SystemExit(3)))])
    assert info.value.code == 3


def test_sec2_edge_generatorexit_fails_closed_and_systemexit_subclass_propagates():
    """SEC-2 edge: GeneratorExit fails closed; a SystemExit subclass is re-raised."""
    e = eng_mod()
    v = e.evaluate(make_request(), [FakeRule("R-g", 1, raiser(GeneratorExit()))])
    assert v == closed("R-g")

    class MyExit(SystemExit):
        pass

    with pytest.raises(SystemExit):
        e.evaluate(make_request(), [FakeRule("R-s", 1, raiser(MyExit(1)))])


# ---------------------------------------------------------------- SEC-3

_OK_CALLED: list = []


def _ok_rule():
    return FakeRule("R-ok", 1, lambda r: _OK_CALLED.append(1) or True)


class _NoScore:
    id = "R-broken"

    def match(self, r):
        return False


class _BadId:
    score = 1

    @property
    def id(self):
        raise RuntimeError("no id")

    def match(self, r):
        return False


_BROKEN_RULES = [
    ("no_score", _NoScore(), "R-broken"),
    ("score_true", FakeRule("R-broken", True, lambda r: False), "R-broken"),
    ("score_neg", FakeRule("R-broken", -1, lambda r: False), "R-broken"),
    ("score_str", FakeRule("R-broken", "5", lambda r: False), "R-broken"),
    ("score_float", FakeRule("R-broken", 5.0, lambda r: False), "R-broken"),
    ("score_none", FakeRule("R-broken", None, lambda r: False), "R-broken"),
    ("id_empty", FakeRule("", 1, lambda r: False), None),
    ("id_int", FakeRule(42, 1, lambda r: False), None),
    ("id_bytes", FakeRule(b"R", 1, lambda r: False), None),
    ("match_none", FakeRule("R-broken", 1, None), "R-broken"),
    ("match_str", FakeRule("R-broken", 1, "callable?"), "R-broken"),
    ("id_raises", _BadId(), None),
]


@pytest.mark.parametrize(
    ("rule", "expected_id"),
    [pytest.param(r, i, id=n) for n, r, i in _BROKEN_RULES],
)
def test_sec3_invalid_rule_fails_closed_before_any_match(rule, expected_id):
    """SEC-3: an invalid rule after a valid one fails closed; the valid one is not called."""
    _OK_CALLED.clear()
    v = eng_mod().evaluate(make_request(), [_ok_rule(), rule])
    assert is_closed(v)
    assert v.rule_id == expected_id
    assert _OK_CALLED == []


def test_sec3_edge_broken_rule_blocks_every_request():
    """SEC-3 edge: a broken rule set blocks harmless requests too."""
    rules = [FakeRule("R-broken", -5, lambda r: False)]
    for path in ("/home", "/admin/users"):
        assert is_closed(eng_mod().evaluate(make_request(path=path), rules))


# ---------------------------------------------------------------- SEC-4


@pytest.mark.parametrize(
    "result",
    [None, 0, 1, "", "yes", [], object(), re.search("a", "a")],
    ids=["none", "zero", "one", "empty", "yes", "list", "object", "match"],
)
def test_sec4_non_bool_result_fails_closed(result):
    """SEC-4: any non-bool match result fails closed."""
    v = eng_mod().evaluate(make_request(), [FakeRule("R-x", 5, lambda r: result)])
    assert v == closed("R-x")


def test_sec4_true_and_false_accepted():
    """SEC-4: True blocks by rule, False passes."""
    e = eng_mod()
    assert e.evaluate(make_request(), [FakeRule("R-x", 5, lambda r: True)]) == block("R-x", 5)
    assert e.evaluate(make_request(), [FakeRule("R-x", 5, lambda r: False)]) == allow()


def test_sec4_edge_bool_lookalikes_refused():
    """SEC-4 edge: values that look like bools but are not fail closed."""

    class Truthy:
        def __bool__(self):
            return True

    for result in (Truthy(), 1.0, b"", (True,)):
        rule = FakeRule("R-x", 5, lambda r, v=result: v)
        assert eng_mod().evaluate(make_request(), [rule]) == closed("R-x")


# ---------------------------------------------------------------- SEC-5

_RULE = FakeRule("R-1", 1, lambda r: False)


def _ns_request():
    r = make_request()
    return SimpleNamespace(
        method=r.method,
        path=r.path,
        query=r.query,
        headers=r.headers,
        body=r.body,
        client_ip=r.client_ip,
    )


@pytest.mark.parametrize("bad", [None, "GET /", {"path": "/"}, 42, b"GET /", "ns"])
def test_sec5_bad_request_fails_closed(bad):
    """SEC-5: a non-Request request fails closed and does not raise."""
    if bad == "ns":
        bad = _ns_request()
    v = eng_mod().evaluate(bad, [_RULE])
    assert is_closed(v) and v.rule_id is None


@pytest.mark.parametrize(
    "make_rules",
    [
        lambda: None,
        lambda: "R-1",
        lambda: iter([_RULE]),
        lambda: {_RULE.id: _RULE},
        lambda: [42],
        lambda: [None],
        lambda: (r for r in [_RULE]),
        lambda: bytearray(b"R"),
    ],
    ids=["none", "str", "iterator", "dict", "list-int", "list-none", "generator", "bytearray"],
)
def test_sec5_bad_rules_fails_closed(make_rules):
    """SEC-5: a malformed rules argument fails closed and does not raise."""
    v = eng_mod().evaluate(make_request(), make_rules())
    assert is_closed(v) and v.rule_id is None


def test_sec5_set_of_rules_refused():
    """SEC-5: a set of rules is refused."""
    rule = FakeRuleHashable("R-1", 1, lambda r: False)
    v = eng_mod().evaluate(make_request(), {rule})
    assert is_closed(v)


def test_sec5_edge_list_subclass_accepted_and_both_args_bad():
    """SEC-5 edge: list subclasses are lists; both arguments bad still fails closed."""

    class MyList(list):
        pass

    e = eng_mod()
    assert e.evaluate(make_request(), MyList([_RULE])) == allow()
    assert is_closed(e.evaluate(None, None))


# ---------------------------------------------------------------- SEC-6


def _leaky_rule():
    return FakeRule("R-leak", 1, raiser(RuntimeError(SECRET)))


def test_sec6_verdict_has_no_exception_text():
    """SEC-6: repr/str of the verdict carry no exception text; fields have plain types."""
    e = eng_mod()
    v = e.evaluate(make_request(), [_leaky_rule()])
    assert SECRET not in repr(v) and SECRET not in str(v)
    for f in dataclasses.fields(v):
        assert isinstance(getattr(v, f.name), (type(None), str, int, bool, e.Action))


def test_sec6_edge_request_values_not_in_verdict_and_chained_cause():
    """SEC-6 edge: request content and a chained cause do not leak either."""

    def match(r):
        try:
            raise KeyError(SECRET)
        except KeyError as inner:
            raise RuntimeError("outer") from inner

    v = eng_mod().evaluate(
        make_request(path="/" + SECRET, body=SECRET.encode()), [FakeRule("R-c", 1, match)]
    )
    assert SECRET not in repr(v)
    assert not any(isinstance(getattr(v, f.name), BaseException) for f in dataclasses.fields(v))


# ---------------------------------------------------------------- SEC-7


def test_sec7_no_output_and_no_log_records(capsys, caplog):
    """SEC-7: evaluate writes nothing to stdout/stderr and creates no log records."""
    import logging

    caplog.set_level(logging.DEBUG)
    e = eng_mod()
    e.evaluate(make_request(), [_leaky_rule()])
    e.evaluate(make_request(), [FakeRule("R-a", 1, lambda r: True)])
    e.evaluate(None, None)
    out = capsys.readouterr()
    assert out.out == "" and out.err == ""
    assert caplog.records == []


# ---------------------------------------------------------------- SEC-8


@pytest.mark.parametrize(
    "over",
    [
        {"method": b"GET"},
        {"method": None},
        {"path": b"/"},
        {"query": None},
        {"body": "text"},
        {"body": bytearray(b"x")},
        {"client_ip": None},
        {"client_ip": 1},
    ],
    ids=[str(i) for i in range(8)],
)
def test_sec8_request_type_errors(over):
    """SEC-8: wrong types raise TypeError."""
    with pytest.raises(TypeError):
        make_request(**over)


def test_sec8_headers_must_be_headers_instance():
    """SEC-8: a plain list of pairs is not Headers."""
    for bad in ([("Host", "example.com")], None, {"Host": "example.com"}):
        with pytest.raises(TypeError):
            make_request(headers=bad)


@pytest.mark.parametrize(
    "pairs",
    [[("a", "b", "c")], [(1, "b")], [("a", 1)], ["ab"], [None], [["a", "b"]], 5],
    ids=["triple", "int-name", "int-value", "str-elem", "none-elem", "list-elem", "not-iterable"],
)
def test_sec8_headers_type_errors(pairs):
    """SEC-8: malformed Headers input raises TypeError."""
    with pytest.raises(TypeError):
        req_mod().Headers(pairs)


@pytest.mark.parametrize(
    "over",
    [
        {"method": ""},
        {"method": "GE T"},
        {"method": "GET\r\n"},
        {"method": "GÉT"},
        {"path": ""},
        {"path": "/a b"},
        {"path": "/a\nHost: x"},
        {"path": "/a\rb"},
        {"query": "a\r\nb"},
        {"query": "a b"},
        {"client_ip": "999.1.1.1"},
        {"client_ip": "example.com"},
        {"client_ip": ""},
        {"client_ip": " 192.0.2.10"},
    ],
    ids=[str(i) for i in range(14)],
)
def test_sec8_request_value_errors(over):
    """SEC-8: invalid values raise ValueError (not AttributeError or a bare Exception)."""
    with pytest.raises(ValueError):
        make_request(**over)


@pytest.mark.parametrize(
    "pair",
    [
        ("", "v"),
        ("Bad Name", "v"),
        ("Hôst", "v"),
        ("X:Y", "v"),
        ("A", "a\r\nSet-Cookie: x"),
        ("A", "a\nb"),
        ("A", "a\rb"),
        ("A\n", "v"),
    ],
    ids=[str(i) for i in range(8)],
)
def test_sec8_header_value_errors(pair):
    """SEC-8: invalid header names and values raise ValueError."""
    with pytest.raises(ValueError):
        req_mod().Headers([pair])


def test_sec8_messages_do_not_echo_value():
    """SEC-8: the rejected value never appears in the exception message."""
    bad = "bad-" + SECRET + "\r\n"
    H = req_mod().Headers
    cases = [
        lambda: make_request(method=bad),
        lambda: make_request(path=bad),
        lambda: make_request(query=bad),
        lambda: make_request(client_ip=bad),
        lambda: make_request(method=bad.encode()),
        lambda: make_request(body=bad),
        lambda: make_request(headers=[(bad, "v")]),
        lambda: make_request(client_ip=[bad]),
        lambda: H([(bad, "v")]),
        lambda: H([("A", bad)]),
        lambda: H([(bad, "v", "w")]),
        lambda: H([(1, bad)]),
        lambda: H([("A", "v")]).get(bad.encode()),
    ]
    for case in cases:
        with pytest.raises((TypeError, ValueError)) as info:
            case()
        assert SECRET not in str(info.value)
        assert SECRET not in repr(info.value)
        assert type(info.value) in (TypeError, ValueError)


# ---------------------------------------------------------------- SEC-9


def test_sec9a_engine_does_no_io(monkeypatch):
    """SEC-9a: evaluate works with sockets and open() booby-trapped."""
    e = eng_mod()
    rule = FakeRule("R-admin", 7, lambda r: r.path.startswith("/admin"))
    hit, miss = make_request(path="/admin/x"), make_request(path="/home")

    def boom(*a, **k):
        raise AssertionError("I/O attempted")

    monkeypatch.setattr(socket, "socket", boom)
    monkeypatch.setattr(builtins, "open", boom)
    assert e.evaluate(hit, [rule]) == block("R-admin", 7)
    assert e.evaluate(miss, [rule]) == allow()


def test_sec9b_import_pulls_no_network_modules():
    """SEC-9b: a fresh isolated interpreter imports both modules without network modules."""
    code = (
        "import sys\n"
        f"sys.path.insert(0, {str(SRC)!r})\n"
        "import waf_from_scratch.engine, waf_from_scratch.request\n"
        "banned = ['socket', 'ssl', 'http', 'urllib', 'asyncio', 'subprocess']\n"
        "import json\n"
        "print(json.dumps([m for m in banned if m in sys.modules]))\n"
    )
    r = subprocess.run(
        [sys.executable, "-I", "-c", code],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
    )
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout.strip().splitlines()[-1]) == []


def test_sec9b_edge_sources_carry_no_network_imports():
    """SEC-9b edge: sources carry no import statement for the banned modules."""
    banned = r"(socket|ssl|http|urllib|asyncio|subprocess|requests|httpx)"
    pat = re.compile(rf"^\s*(import|from)\s+{banned}\b", re.M)
    for name in ("engine.py", "request.py"):
        text = (SRC / "waf_from_scratch" / name).read_text(encoding="utf-8")
        assert not pat.search(text), name


# ---------------------------------------------------------------- SEC-10


def test_sec10_inputs_unchanged():
    """SEC-10: evaluate leaves the rule list and the request untouched."""
    rules = [FakeRule("R-a", 1, lambda r: False), FakeRule("R-b", 2, lambda r: True)]
    snapshot = list(rules)
    request = make_request()
    eng_mod().evaluate(request, rules)
    assert len(rules) == len(snapshot)
    assert all(a is b for a, b in zip(rules, snapshot, strict=True))
    assert request == make_request()
    assert [(r.id, r.score) for r in rules] == [("R-a", 1), ("R-b", 2)]


def test_sec10_rule_cannot_mutate_request():
    """SEC-10: a rule that tries setattr on the request fails closed; path unchanged."""
    attr = "path"

    def match(r):
        setattr(r, attr, "/x")
        return False

    request = make_request()
    v = eng_mod().evaluate(request, [FakeRule("R-mut", 1, match)])
    assert v == closed("R-mut")
    assert request.path == "/index.html"


def test_sec10_edge_rule_cannot_mutate_headers():
    """SEC-10 edge: a rule cannot mutate headers via the public API; tuple input untouched."""

    def match(r):
        r.headers.items()[0] = ("X", "y")
        return False

    request = make_request()
    rules = (FakeRule("R-mut", 1, match),)
    v = eng_mod().evaluate(request, rules)
    assert v == closed("R-mut")
    assert request.headers.items() == (("Host", "example.com"),)
    assert len(rules) == 1


# ---------------------------------------------------------------- SEC-11


def test_sec11_deterministic_100_calls():
    """SEC-11: 100 calls give equal verdicts."""
    rules = [FakeRule("R-a", 1, lambda r: False), FakeRule("R-b", 2, lambda r: r.path == "/x")]
    request = make_request(path="/x")
    first = eng_mod().evaluate(request, rules)
    assert all(eng_mod().evaluate(request, rules) == first for _ in range(100))


def test_sec11_no_state_between_requests():
    """SEC-11: A blocked, B allowed, A blocked again."""
    e = eng_mod()
    rules = [FakeRule("R-admin", 7, lambda r: r.path.startswith("/admin"))]
    a, b = make_request(path="/admin/users"), make_request(path="/home")
    v1 = e.evaluate(a, rules)
    assert e.evaluate(b, rules) == allow()
    v2 = e.evaluate(a, rules)
    assert v1 == v2 == block("R-admin", 7)


def test_sec11_edge_failure_does_not_poison_later_calls():
    """SEC-11 edge: a fail-closed call does not affect the next valid call."""
    e = eng_mod()
    assert is_closed(e.evaluate(None, []))
    assert e.evaluate(make_request(), []) == allow()
    assert is_closed(e.evaluate(make_request(), [FakeRule("R", -1, lambda r: False)]))
    assert e.evaluate(make_request(), [FakeRule("R", 1, lambda r: False)]) == allow()


# ---------------------------------------------------------------- SEC-12


def _big_headers():
    pairs = [(f"X-H{i}", f"v{i}") for i in range(10_000)]
    pairs += [("X-Repeat", str(i)) for i in range(5_000)]
    return req_mod().Headers(pairs)


def test_sec12_large_request_builds_and_evaluates():
    """SEC-12 (a)(b): 10 MB body, 1 MB path, 15 000 headers build; size rule blocks in time."""
    start = time.monotonic()
    request = make_request(
        body=b"A" * 10_000_000, path="/" + "a" * 1_000_000, headers=_big_headers()
    )
    assert time.monotonic() - start < LIMIT
    assert len(request.headers) == 15_000
    assert len(request.headers.get_all("x-repeat")) == 5_000
    rule = FakeRule("R-size", 1, lambda r: len(r.body) > 1_000_000)
    start = time.monotonic()
    v = eng_mod().evaluate(request, [rule])
    assert time.monotonic() - start < LIMIT
    assert v == block("R-size", 1)


def test_sec12_many_rules_in_time():
    """SEC-12 (c): 10 000 non-matching rules allow within the bound."""
    rules = [FakeRule(f"R-{i}", 1, lambda r: False) for i in range(10_000)]
    start = time.monotonic()
    v = eng_mod().evaluate(make_request(), rules)
    assert time.monotonic() - start < LIMIT
    assert v == allow()


def test_sec12_edge_hostile_long_values_in_time():
    """SEC-12 edge: long near-miss method/value strings validate in linear time."""
    start = time.monotonic()
    with pytest.raises(ValueError):
        make_request(method="A" * 1_000_000 + " ")
    with pytest.raises(ValueError):
        make_request(query="q" * 1_000_000 + "\n")
    with pytest.raises(ValueError):
        req_mod().Headers([("A", "v" * 1_000_000 + "\r")])
    big_ok = req_mod().Headers([("A", "v" * 1_000_000)])
    assert len(big_ok.get("a")) == 1_000_000
    assert time.monotonic() - start < LIMIT


# ---------------------------------------------------------------- Phase 2 findings (round 1)


class _LyingStr(str):
    """A str subclass whose iteration and containment lie about the content."""

    def __iter__(self):
        return iter("a")

    def __contains__(self, item):
        return False


@pytest.mark.parametrize("field", ["method", "path", "query"])
def test_sec8_str_subclass_cannot_bypass_validation(field):
    """SEC-8 (round 1 finding): a str subclass must not smuggle CR/LF past validation."""
    try:
        r = make_request(**{field: _LyingStr("x\r\nInjected: 1")})
    except (TypeError, ValueError):
        return
    assert "\r" not in str(getattr(r, field))


def test_sec8_str_subclass_header_cannot_bypass_validation():
    """SEC-8 (round 1 finding): same bypass through Headers name and value."""
    for pair in ((_LyingStr("X\r\n"), "v"), ("X", _LyingStr("a\r\nb"))):
        try:
            h = req_mod().Headers([pair])
        except (TypeError, ValueError):
            continue
        assert all("\r" not in n + v for n, v in h.items())


def test_sec6_rule_id_subclass_cannot_control_verdict_repr():
    """SEC-6 (round 1 finding): a str-subclass rule id must not control repr(verdict)."""

    class LeakId(str):
        def __repr__(self):
            return SECRET

    rule = SimpleNamespace(id=LeakId("R"), score=-1, match=lambda r: False)
    v = eng_mod().evaluate(make_request(), [rule])
    assert SECRET not in repr(v) and SECRET not in str(v)


def test_sec6_request_repr_does_not_contain_body():
    """SEC-6 / checklist 7 (round 1 finding): repr(Request) must not dump the body."""
    r = make_request(body=SECRET.encode(), path="/p")
    assert SECRET not in repr(r)
