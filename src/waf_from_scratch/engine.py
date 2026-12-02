"""The decision core: run rules over a request and return a verdict.

Design: fail closed. If anything is wrong (bad request, bad rule set, a rule that raises or
returns something other than a bool) the verdict is BLOCK with ``fail_closed=True``. A broken
filter must never turn into an open door.

Every exception is caught, including ``BaseException`` subclasses such as ``MemoryError`` or
``RecursionError``: the engine decides "block" itself instead of leaving the caller to guess.
Two are re-raised unchanged, ``KeyboardInterrupt`` and ``SystemExit``, because they are not
request errors: they mean the operator wants the process to stop (Ctrl-C, ``sys.exit()``).

The engine does no I/O and keeps no state. Exception details are discarded on purpose; the
structured logger (R-02) will own error reporting.
"""

from __future__ import annotations

import enum
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from waf_from_scratch.request import Request


class Action(enum.Enum):
    ALLOW = "allow"
    BLOCK = "block"


@dataclass(frozen=True)
class Verdict:
    """Outcome of one evaluation. Holds no exception text or request data."""

    action: Action
    rule_id: str | None
    score: int
    fail_closed: bool


class Rule(Protocol):
    """Shape of a rule. The engine checks these attributes itself at evaluation time."""

    id: str  # non-empty
    score: int  # int, not bool, >= 0
    match: Callable[[Request], bool]  # must return exactly True or False


_ALLOW = Verdict(Action.ALLOW, None, 0, False)


def _fail_closed(rule_id: str | None) -> Verdict:
    return Verdict(Action.BLOCK, rule_id, 0, True)


def evaluate(request: Request, rules: list[Rule] | tuple[Rule, ...]) -> Verdict:
    """Block on the first matching rule, allow if none matches, fail closed on any error."""
    current_id: str | None = None  # id of the rule being processed, for fail-closed verdicts
    try:
        if not isinstance(request, Request):
            return _fail_closed(None)
        if not isinstance(rules, (list, tuple)):
            return _fail_closed(None)

        # Validate the whole rule set first, so a broken set blocks every request.
        checked: list[tuple[str, int, Callable[[Request], bool]]] = []
        for rule in rules:
            current_id = None
            rule_id = rule.id
            if not isinstance(rule_id, str):
                return _fail_closed(None)
            # Plain str copy: a subclass must not control how the verdict prints.
            rule_id = str.__str__(rule_id)
            if not rule_id:
                return _fail_closed(None)
            current_id = rule_id
            score = rule.score
            if not isinstance(score, int) or isinstance(score, bool) or score < 0:
                return _fail_closed(current_id)
            match = rule.match
            if not callable(match):
                return _fail_closed(current_id)
            checked.append((rule_id, score, match))

        for rule_id, score, match in checked:
            current_id = rule_id
            result = match(request)
            if result is True:
                return Verdict(Action.BLOCK, rule_id, score, False)
            if result is not False:
                return _fail_closed(rule_id)
        return _ALLOW
    except (KeyboardInterrupt, SystemExit):
        raise
    except BaseException:
        return _fail_closed(current_id)
