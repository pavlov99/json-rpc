"""Protocol-independent JSON-RPC data: calls and their replies.

The wire formats (:mod:`jsonrpc.v2`, and :mod:`jsonrpc.v1` for JSON-RPC 1.0)
turn deserialized JSON into these objects and back. All validation happens
there; the objects themselves are plain, immutable data.

A notification is a :class:`Call` whose id is :data:`NO_ID`: JSON-RPC 2.0
tells a notification by the *absence* of ``id``, and ``null`` is a valid id.

.. versionadded: 2.0
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Final, Literal, TypeAlias

from .errors import JSONRPCError

__all__ = ["NO_ID", "Call", "Failure", "Id", "NoId", "Reply", "Result", "Version"]

Version: TypeAlias = Literal["1.0", "2.0"]

#: A request id. JSON-RPC 2.0 allows a string, a number or null; JSON-RPC 1.0
#: allows any JSON value ("This can be of any type").
Id: TypeAlias = str | int | float | bool | list[Any] | dict[str, Any] | None


class NoId:
    """Type of :data:`NO_ID`, the id of a notification (no ``id`` sent)."""

    _instance: "NoId | None" = None

    def __new__(cls) -> "NoId":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __repr__(self) -> str:
        return "NO_ID"

    def __reduce__(self) -> str:
        return "NO_ID"  # pickles as the module-level singleton


#: The id of a notification: the request had no ``id`` member.
NO_ID: Final = NoId()


def _no_kwargs() -> Mapping[str, Any]:
    # A factory, not a shared default: Python 3.11 dataclasses reject
    # unhashable defaults such as MappingProxyType.
    return MappingProxyType({})


@dataclass(frozen=True, slots=True)
class Call:
    """A method call parsed from a request.

    ``args`` and ``kwargs`` come from ``params`` given as an array or an
    object; ``kwargs`` is read-only, so a method can't change the request.
    """

    method: str
    args: tuple[Any, ...] = ()
    kwargs: Mapping[str, Any] = field(default_factory=_no_kwargs)
    id: Id | NoId = NO_ID
    version: Version = "2.0"

    @property
    def is_notification(self) -> bool:
        """True if no response must be sent."""
        return self.id is NO_ID


@dataclass(frozen=True, slots=True)
class Result:
    """A successful reply. ``value`` may be None (``"result": null``)."""

    id: Id
    value: Any
    version: Version = "2.0"


@dataclass(frozen=True, slots=True)
class Failure:
    """An error reply, for a call or for a request that couldn't be parsed."""

    id: Id
    error: JSONRPCError
    version: Version = "2.0"


#: What a call produces: a result or an error.
Reply: TypeAlias = Result | Failure
