"""JSON-RPC 1.0 wire format: https://www.jsonrpc.org/specification_v1

:func:`parse` turns a deserialized 1.0 request into a
:class:`~jsonrpc.models.Call` or a :class:`~jsonrpc.models.Failure`;
:func:`render` turns a reply into a 1.0 response object. Neither raises on
client input, does I/O or (de)serializes.

Differences from 2.0 (:mod:`jsonrpc.v2`), all from the 1.0 specification:

- No ``"jsonrpc"`` member, and no batches.
- ``method``, ``params`` and ``id`` are all present: "It has three
  properties". ``params`` is "An Array"; named parameters don't exist.
- ``id`` "can be of any type", so objects, arrays and booleans are valid ids.
  A notification is a request whose id is null ("id - Must be null").
- A response has both ``result`` and ``error``; the one not used is null.
- The error object's format isn't specified; this module uses the 2.0 one
  (``code``, ``message``, optional ``data``).

The 1.0 specification says "Non-valid requests or responses must result in
closing the connection" and defines no error response for them. :func:`parse`
returns a :class:`~jsonrpc.models.Failure` for an invalid request, as
:mod:`jsonrpc.v2` does; whether the server replies or closes the connection
is decided by the server.

.. versionadded: 2.0
"""

import math
from typing import Any

from .errors import InvalidRequestError
from .models import NO_ID, Call, Failure, Id, NoId, Reply, Result

__all__ = ["parse", "render"]

_MEMBERS = frozenset({"method", "params", "id"})


class _Invalid(Exception):
    """A request object that is not valid JSON-RPC 1.0 (internal)."""


def parse(data: Any) -> Call | Failure:
    """Parse a deserialized JSON-RPC 1.0 request.

    A JSON array is not a request: 1.0 has no batches.
    """
    try:
        return _parse(data)
    except _Invalid:
        return Failure(id=None, error=InvalidRequestError(), version="1.0")


def render(reply: Reply) -> dict[str, Any]:
    """The response object for a reply: always ``result``, ``error`` and ``id``."""
    if isinstance(reply, Result):
        return {"result": reply.value, "error": None, "id": reply.id}
    return {"result": None, "error": reply.error.to_dict(), "id": reply.id}


def _parse(data: Any) -> Call:
    if not isinstance(data, dict):
        raise _Invalid("request is not an object")

    if data.keys() != _MEMBERS:
        raise _Invalid('a request has exactly "method", "params" and "id"')

    method = data["method"]
    if not isinstance(method, str):
        raise _Invalid('"method" must be a string')

    params = data["params"]
    if not isinstance(params, list):
        raise _Invalid('"params" must be an array')

    return Call(
        method=method,
        args=tuple(params),
        id=_parse_id(data["id"]),
        version="1.0",
    )


def _parse_id(value: Any) -> Id | NoId:
    """Any JSON value; null makes the request a notification."""
    if value is None:
        return NO_ID
    if not _is_json_value(value):
        raise _Invalid('"id" must be a JSON value')
    return value  # type: ignore[no-any-return]


def _is_json_value(value: Any) -> bool:
    """True for values JSON can represent: no NaN or Infinity, which
    Python's json module accepts but which are not JSON numbers."""
    if isinstance(value, float):
        return math.isfinite(value)
    if isinstance(value, list):
        return all(_is_json_value(item) for item in value)
    if isinstance(value, dict):
        return all(
            isinstance(key, str) and _is_json_value(item) for key, item in value.items()
        )
    return value is None or isinstance(value, (str, int, bool))
