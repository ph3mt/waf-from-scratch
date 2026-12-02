"""One HTTP request as validated, immutable data.

"Normalised" here means structured and checked, not decoded: path and query are kept raw.
Decoding and path normalisation come later (R-06).

Validation uses only set membership and substring tests, so its cost is linear in the input
size (no backtracking regular expressions). Error messages name the field and never repeat
the rejected value, so a hostile value cannot leak into logs through an exception.
"""

from __future__ import annotations

import ipaddress
import string
from collections.abc import Iterable
from dataclasses import dataclass, field

# RFC 9110 "token" characters: ASCII letters, digits and !#$%&'*+-.^_`|~
_TOKEN_CHARS = frozenset(string.ascii_letters + string.digits + "!#$%&'*+-.^_`|~")
# Lower-cases ASCII letters only (str.lower() would also fold some non-ASCII characters).
_ASCII_LOWER = str.maketrans(string.ascii_uppercase, string.ascii_lowercase)


def _is_token(text: str) -> bool:
    return bool(text) and _TOKEN_CHARS.issuperset(text)


def _fold(name: str) -> str:
    return str.translate(name, _ASCII_LOWER)


class Headers:
    """Immutable, ordered collection of (name, value) pairs with case-insensitive lookup."""

    __slots__ = ("_pairs", "_index")

    def __init__(self, pairs: Iterable[tuple[str, str]] = ()) -> None:
        try:
            items = list(pairs)
        except Exception:
            # Never let an arbitrary iterable's own exception (and its text) escape.
            raise TypeError("headers pairs must be an iterable") from None
        checked: list[tuple[str, str]] = []
        index: dict[str, list[str]] = {}
        for pair in items:
            if type(pair) is not tuple or len(pair) != 2:
                raise TypeError("each header must be a (name, value) tuple")
            name, value = pair
            # Exact str only: a subclass could override "in" or iteration and lie to the checks.
            if type(name) is not str or type(value) is not str:
                raise TypeError("header name and value must be str")
            if not _is_token(name):
                raise ValueError("invalid header name")
            if "\r" in value or "\n" in value:
                raise ValueError("invalid header value")
            checked.append((name, value))
            # The index makes get/get_all O(1) instead of scanning all pairs.
            index.setdefault(_fold(name), []).append(value)
        object.__setattr__(self, "_pairs", tuple(checked))
        object.__setattr__(self, "_index", {k: tuple(v) for k, v in index.items()})

    def __setattr__(self, name: str, value: object) -> None:
        raise AttributeError("Headers is immutable")

    def __delattr__(self, name: str) -> None:
        raise AttributeError("Headers is immutable")

    @staticmethod
    def _key(name: object) -> str:
        if not isinstance(name, str):
            raise TypeError("header name must be str")
        return _fold(name)

    def __repr__(self) -> str:
        return f"Headers(<{len(self._pairs)} pairs>)"

    def get(self, name: str) -> str | None:
        values = self._index.get(self._key(name))
        return values[0] if values else None

    def get_all(self, name: str) -> tuple[str, ...]:
        return self._index.get(self._key(name), ())

    def items(self) -> tuple[tuple[str, str], ...]:
        return self._pairs

    def __contains__(self, name: object) -> bool:
        return self._key(name) in self._index

    def __len__(self) -> int:
        return len(self._pairs)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Headers):
            return NotImplemented
        return self._pairs == other._pairs

    def __hash__(self) -> int:
        return hash(self._pairs)


@dataclass(frozen=True)
class Request:
    """A validated request. All six fields are required; the object cannot be changed."""

    method: str
    path: str
    query: str
    headers: Headers
    body: bytes = field(repr=False)  # never dump a body into logs
    client_ip: str

    def __post_init__(self) -> None:
        for label, value in (
            ("method", self.method),
            ("path", self.path),
            ("query", self.query),
            ("client_ip", self.client_ip),
        ):
            if type(value) is not str:  # exact str, as in Headers
                raise TypeError(f"{label} must be str")
        if not isinstance(self.headers, Headers):
            raise TypeError("headers must be a Headers instance")
        if type(self.body) is not bytes:
            raise TypeError("body must be bytes")

        if not _is_token(self.method):
            raise ValueError("invalid method")
        if not self.path or _has_line_break_or_space(self.path):
            raise ValueError("invalid path")
        if _has_line_break_or_space(self.query):
            raise ValueError("invalid query")
        try:
            ipaddress.ip_address(self.client_ip)
        except ValueError:
            valid_ip = False
        else:
            valid_ip = True
        if not valid_ip:
            # Raised outside the except block so the library message (which echoes the
            # value) is not chained to our error.
            raise ValueError("invalid client_ip")


def _has_line_break_or_space(text: str) -> bool:
    return "\r" in text or "\n" in text or " " in text
