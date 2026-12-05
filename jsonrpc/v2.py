"""JSON-RPC 2.0 wire format: https://www.jsonrpc.org/specification

:func:`parse` turns a deserialized request (single or batch) into
:class:`~jsonrpc.models.Call` and :class:`~jsonrpc.models.Failure` objects;
:func:`render` turns a reply into a response object. Neither raises on client
input, and neither does I/O or (de)serialization: that is the server's job.

.. versionadded: 2.0
"""

import math
from types import MappingProxyType
from typing import Any

from .errors import InvalidRequestError
from .models import NO_ID, Call, Failure, Id, NoId, Reply, Result

__all__ = ["parse", "parse_request", "render"]

_REQUIRED = frozenset({"jsonrpc", "method"})
_ALLOWED = frozenset({"jsonrpc", "method", "params", "id"})


class _Invalid(Exception):
    """A request object that is not valid JSON-RPC 2.0 (internal)."""


def parse(data: Any) -> Call | Failure | list[Call | Failure]:
    """Parse a deserialized JSON-RPC 2.0 request or batch.

    Returns a list for a batch (a JSON array), with one item per element in
    the same order: each element is parsed on its own, so an invalid one
    becomes a :class:`Failure` and the others are still calls. An empty
    batch, or anything that is neither an object nor an array, is a single
    Invalid Request failure.
    """
    if isinstance(data, list):
        if not data:
            return _invalid_request()
        return [parse_request(element) for element in data]
    return parse_request(data)


def parse_request(data: Any) -> Call | Failure:
    """Parse one request object."""
    try:
        return _parse(data)
    except _Invalid:
        return _invalid_request()


def render(reply: Reply) -> dict[str, Any]:
    """The response object for a reply."""
    if isinstance(reply, Result):
        return {"jsonrpc": "2.0", "result": reply.value, "id": reply.id}
    return {"jsonrpc": "2.0", "error": reply.error.to_dict(), "id": reply.id}


def _invalid_request() -> Failure:
    # The spec: if the id can't be determined (Parse error, Invalid Request),
    # the response id is null.
    return Failure(id=None, error=InvalidRequestError())


def _parse(data: Any) -> Call:
    if not isinstance(data, dict):
        raise _Invalid("request is not an object")

    keys = data.keys()
    if not _REQUIRED <= keys <= _ALLOWED:
        raise _Invalid("missing or unknown members")

    if data["jsonrpc"] != "2.0" or not isinstance(data["jsonrpc"], str):
        raise _Invalid('"jsonrpc" must be "2.0"')

    method = data["method"]
    if not isinstance(method, str):
        raise _Invalid('"method" must be a string')

    # "If present, parameters for the rpc call MUST be provided as a
    # Structured value": an absent member means no params, but null (or any
    # other non-structured value) is an Invalid Request.
    args: tuple[Any, ...] = ()
    kwargs: dict[str, Any] = {}
    if "params" in data:
        params = data["params"]
        if isinstance(params, list):
            args = tuple(params)
        elif isinstance(params, dict):
            kwargs = dict(params)
        else:
            raise _Invalid('"params" must be an array or an object')

    return Call(
        method=method,
        args=args,
        kwargs=MappingProxyType(kwargs),
        id=_parse_id(data["id"]) if "id" in data else NO_ID,
        version="2.0",
    )


def _parse_id(value: Any) -> Id | NoId:
    """A String, a Number or null. Not a boolean, and not NaN or Infinity,
    which Python's json module accepts but which are not JSON Numbers."""
    if value is None or isinstance(value, str):
        return value
    if isinstance(value, bool):
        raise _Invalid('"id" must be a string, a number or null')
    if isinstance(value, int):
        return value
    if isinstance(value, float) and math.isfinite(value):
        return value
    raise _Invalid('"id" must be a string, a number or null')
