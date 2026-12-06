"""The call a method is running for: :func:`current_call`.

::

    from jsonrpc import current_call

    @dispatcher.add_method
    def whoami():
        return current_call().context["user"]

    server.handle(body, context={"user": request.user})

The server sets the current call around each method call, using a
:mod:`contextvars` variable, so it is right for each call in a batch, in
threads, and (with the async server) in concurrent tasks. Transports put
their own data, such as the framework's request object, into ``context``.

.. versionadded: 2.0
"""

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any

from .models import Call, Id, NoId

__all__ = ["CallContext", "current_call", "use_call"]


def _empty() -> Mapping[str, Any]:
    return MappingProxyType({})


@dataclass(frozen=True, slots=True)
class CallContext:
    """The call being handled and the transport's context for it."""

    #: The parsed call.
    call: Call
    #: Data from the transport, read-only: e.g. ``{"request": request}``.
    context: Mapping[str, Any] = field(default_factory=_empty)

    @property
    def method(self) -> str:
        return self.call.method

    @property
    def args(self) -> tuple[Any, ...]:
        return self.call.args

    @property
    def kwargs(self) -> Mapping[str, Any]:
        return self.call.kwargs

    @property
    def id(self) -> Id | NoId:
        return self.call.id


_current: ContextVar[CallContext] = ContextVar("jsonrpc.current_call")


def current_call() -> CallContext:
    """The call the server is running right now.

    Raises:
        LookupError: Outside a call, e.g. when the method is called
            directly in a test; see :func:`use_call`.
    """
    try:
        return _current.get()
    except LookupError:
        raise LookupError(
            "current_call() is only available while the server runs a method; "
            "in tests, wrap the call in jsonrpc.use_call(...)"
        ) from None


@contextmanager
def use_call(
    call: Call, context: Mapping[str, Any] | None = None
) -> Iterator[CallContext]:
    """Make ``call`` the current call inside the ``with`` block.

    The server uses it around each method call; tests can use it to call a
    method directly::

        with use_call(Call("whoami"), context={"user": "ada"}):
            assert whoami() == "ada"
    """
    current = CallContext(call, MappingProxyType(dict(context or {})))
    token = _current.set(current)
    try:
        yield current
    finally:
        _current.reset(token)
