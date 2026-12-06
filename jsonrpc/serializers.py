"""Serializers: turn request bytes into Python data and replies into bytes.

A serializer is any object with ``loads`` and ``dumps`` (:class:`Serializer`).
The contract, which :class:`~jsonrpc.server.Server` relies on:

- ``loads(payload)`` returns the deserialized request, or raises any
  exception if the payload isn't valid; the server answers -32700 Parse error.
- ``dumps(obj)`` returns valid JSON as ``bytes`` (``str`` is accepted and
  encoded as UTF-8), or raises any exception if ``obj`` can't be represented;
  the server then answers -32603 Internal error for that reply. It must never
  produce invalid JSON, such as ``NaN``: some JSON libraries write ``null``
  for it, which is valid but changes the value, so decide deliberately.

.. versionadded: 2.0
"""

import json
from collections.abc import Callable
from typing import Any, Protocol

__all__ = ["JSONSerializer", "Serializer"]


class Serializer(Protocol):
    """What :class:`~jsonrpc.server.Server` needs from a serializer."""

    def loads(self, payload: bytes | str) -> Any: ...

    def dumps(self, obj: Any) -> bytes | str: ...


def _reject_constant(name: str) -> Any:
    raise ValueError(f"{name} is not valid JSON")


class JSONSerializer:
    """The default serializer, using the standard library's :mod:`json`.

    Strict, as the JSON specification requires: ``NaN``, ``Infinity`` and
    ``-Infinity`` are rejected in requests (Python's ``json`` accepts them)
    and raise in responses instead of being written as invalid literals.

    Args:
        default: Called for objects ``json`` can't serialize, as in
            :func:`json.dumps`; for example ``lambda o: o.isoformat()`` for
            datetimes. It should raise ``TypeError`` for anything it can't
            handle.
    """

    def __init__(self, default: Callable[[Any], Any] | None = None) -> None:
        self.default = default

    def loads(self, payload: bytes | str) -> Any:
        # bytes: json detects UTF-8, UTF-16 and UTF-32; undecodable bytes
        # raise UnicodeDecodeError, a ValueError.
        return json.loads(payload, parse_constant=_reject_constant)

    def dumps(self, obj: Any) -> bytes:
        return json.dumps(obj, allow_nan=False, default=self.default).encode("utf-8")
