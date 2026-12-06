"""The JSON-RPC server: request bytes in, response bytes out.

::

    from jsonrpc import Dispatcher, Server

    dispatcher = Dispatcher()

    @dispatcher.add_method
    def add(a, b):
        return a + b

    server = Server(dispatcher)
    response = server.handle(
        b'{"jsonrpc": "2.0", "method": "add", "params": [1, 2], "id": 1}'
    )
    response.body  # b'{"jsonrpc": "2.0", "result": 3, "id": 1}'

The server does no I/O. A transport passes it the request body and acts on
the :class:`Response`: send ``body``; send nothing if it is None (a request
with only notifications; over HTTP, 204); close the connection if ``close``
is true (an invalid JSON-RPC 1.0 request; over HTTP, 400).

:meth:`Server.handle` is :meth:`~Server.parse`, :meth:`~Server.dispatch` and
:meth:`~Server.render` in a row; custom transports can call them directly.

.. versionadded: 2.0
"""

import inspect
import json
import logging
from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass
from typing import Any, TypeAlias

from . import v1, v2
from .context import use_call
from .errors import (
    InternalError,
    InvalidParamsError,
    InvalidRequestError,
    JSONRPCError,
    MethodNotFoundError,
    ParseError,
    ServerError,
)
from .models import Call, Failure, NoId, Reply, Result, Version
from .serializers import JSONSerializer, Serializer

__all__ = ["ErrorHandler", "Response", "Server"]

logger = logging.getLogger(__name__)

#: A parsed request: one call or failure, or a batch of them.
Parsed: TypeAlias = Call | Failure | list[Call | Failure]

#: What a request produces: one reply, a list for a batch, or None when
#: nothing must be sent (only notifications).
Replies: TypeAlias = Reply | list[Reply] | None

#: ``error_handler(call, exception)``: return a JSONRPCError to send instead
#: of the default error, or None to keep the default.
ErrorHandler: TypeAlias = Callable[[Call, Exception], JSONRPCError | None]

_VERSIONS = frozenset({"1.0", "2.0"})

# A reply, with the name of the method that produced it (None for requests
# that couldn't be parsed), so serialization failures can name the method.
_Answer: TypeAlias = tuple[str | None, Reply]


@dataclass(frozen=True, slots=True)
class Response:
    """What the transport sends back for a request."""

    #: The serialized response, or None: send nothing (HTTP 204).
    body: bytes | None
    #: True for an invalid JSON-RPC 1.0 request: the 1.0 specification says
    #: "Non-valid requests ... must result in closing the connection" and
    #: defines no error response. HTTP transports answer 400.
    close: bool = False


class _Rejected(Exception):
    """A call the server refuses before running it (internal)."""

    def __init__(self, error: JSONRPCError) -> None:
        super().__init__(error.message)
        self.error = error


class Server:
    """A JSON-RPC server for a set of methods.

    Args:
        methods: Method names mapped to callables: a
            :class:`~jsonrpc.dispatcher.Dispatcher` or any mapping.
        serializer: Turns request bytes into data and replies into bytes;
            :class:`~jsonrpc.serializers.JSONSerializer` by default.
        versions: The protocol versions to accept: ``{"2.0"}`` (default),
            ``{"1.0", "2.0"}`` or ``{"1.0"}``. JSON-RPC 1.0 is opt-in, so a
            2.0 request that forgets ``"jsonrpc"`` is an Invalid Request
            rather than a 1.0 call.
        error_handler: Called with the call and the exception whenever a
            method raises, including for notifications. Return a
            :class:`~jsonrpc.errors.JSONRPCError` to send instead of the
            default, or None to keep the default: the error itself if the
            method raised a JSONRPCError, otherwise -32000 Server error with
            no data. Unhandled exceptions are logged before it's called.
        max_batch_size: A batch with more requests gets a single -32600
            Invalid Request and none of its calls run. None disables the
            limit.

    Method params are bound to the method's signature before it is called:
    if they don't fit, the client gets -32602 Invalid params and the method
    doesn't run. A ``TypeError`` raised inside the method is a server error
    like any other exception. Decorators that change a method's signature
    must set ``__signature__``.
    """

    def __init__(
        self,
        methods: Mapping[str, Callable[..., Any]],
        *,
        serializer: Serializer | None = None,
        versions: Collection[str] = ("2.0",),
        error_handler: ErrorHandler | None = None,
        max_batch_size: int | None = 100,
    ) -> None:
        accepted = frozenset(versions)
        if not accepted or not accepted <= _VERSIONS:
            raise ValueError(f"versions must be a non-empty subset of {set(_VERSIONS)}")
        if max_batch_size is not None and max_batch_size < 1:
            raise ValueError("max_batch_size must be at least 1, or None")

        self.methods = methods
        self.serializer: Serializer = serializer or JSONSerializer()
        self.versions = accepted
        self.error_handler = error_handler
        self.max_batch_size = max_batch_size
        # method name -> (callable, its signature or None if unavailable)
        self._signatures: dict[
            str, tuple[Callable[..., Any], inspect.Signature | None]
        ] = {}

    # -- the whole request -------------------------------------------------

    def handle(
        self, payload: bytes | str, context: Mapping[str, Any] | None = None
    ) -> Response:
        """Handle a request; never raises on client input.

        ``context`` is the transport's data for this request, e.g.
        ``{"request": request}``; methods read it through
        :func:`~jsonrpc.context.current_call`.
        """
        parsed = self.parse(payload)
        if isinstance(parsed, Failure) and parsed.version == "1.0":
            return Response(body=None, close=True)
        return Response(body=self._render(self._answer(parsed, context)))

    # -- the three steps ---------------------------------------------------

    def parse(self, payload: bytes | str) -> Parsed:
        """Deserialize and validate a request; never raises.

        A :class:`~jsonrpc.models.Failure` with version "1.0" means an
        invalid JSON-RPC 1.0 request: the connection must be closed.
        """
        try:
            data = self.serializer.loads(payload)
        except Exception:
            return Failure(id=None, error=ParseError(), version=self._fallback_version)

        if "2.0" not in self.versions:
            return v1.parse(data)  # a batch or a 2.0 request is invalid in 1.0
        if isinstance(data, dict) and "jsonrpc" not in data and "1.0" in self.versions:
            return v1.parse(data)
        if (
            isinstance(data, list)
            and self.max_batch_size is not None
            and len(data) > self.max_batch_size
        ):
            return Failure(
                id=None,
                error=InvalidRequestError(data={"max_batch_size": self.max_batch_size}),
            )
        return v2.parse(data)

    def dispatch(
        self, parsed: Parsed, context: Mapping[str, Any] | None = None
    ) -> Replies:
        """Call the methods and return the replies (notifications excluded)."""
        answers = self._answer(parsed, context)
        if answers is None or isinstance(answers, tuple):
            return None if answers is None else answers[1]
        return [reply for _, reply in answers]

    def render(self, replies: Replies) -> bytes | None:
        """Serialize replies; a reply that can't be serialized becomes an
        Internal error for its id. Never raises."""
        if replies is None:
            return None
        if isinstance(replies, list):
            return self._render([(None, reply) for reply in replies])
        return self._render((None, replies))

    # -- calling methods ---------------------------------------------------

    def call(
        self, call: Call, context: Mapping[str, Any] | None = None
    ) -> Reply | None:
        """Run one call; None for a notification.

        :func:`~jsonrpc.context.current_call` returns this call while the
        method and the ``error_handler`` run.
        """
        with use_call(call, context):
            return self._run(call)

    def _run(self, call: Call) -> Reply | None:
        try:
            value = self._invoke(call)
        except _Rejected as rejected:
            error = rejected.error
        except Exception as exc:
            error = self._error_for(call, exc)
        else:
            if isinstance(call.id, NoId):  # a notification: no reply
                return None
            return Result(call.id, value, call.version)
        if isinstance(call.id, NoId):
            return None
        return Failure(call.id, error, call.version)

    def _invoke(self, call: Call) -> Any:
        try:
            method = self.methods[call.method]
        except KeyError:
            raise _Rejected(MethodNotFoundError()) from None

        signature = self._signature(call.method, method)
        if signature is not None:
            try:
                signature.bind(*call.args, **call.kwargs)
            except TypeError as exc:
                raise _Rejected(InvalidParamsError(str(exc))) from None

        result = method(*call.args, **call.kwargs)
        if inspect.isawaitable(result):
            if inspect.iscoroutine(result):
                result.close()  # no "coroutine was never awaited" warning
            logger.error(
                "Method %r returned an awaitable; async methods need the async server",
                call.method,
            )
            raise _Rejected(InternalError())
        return result

    def _signature(
        self, name: str, method: Callable[..., Any]
    ) -> inspect.Signature | None:
        cached = self._signatures.get(name)
        if cached is not None and cached[0] is method:
            return cached[1]
        try:
            signature: inspect.Signature | None = inspect.signature(method)
        except (TypeError, ValueError):  # some builtins have no signature
            signature = None
        self._signatures[name] = (method, signature)
        return signature

    def _error_for(self, call: Call, exc: Exception) -> JSONRPCError:
        """The error to send for an exception raised by a method."""
        if isinstance(exc, JSONRPCError):
            default: JSONRPCError = exc
        else:
            # The details go to the log, not to the client.
            logger.exception(
                "Method %r raised an exception (id=%r)", call.method, call.id
            )
            default = ServerError()

        if self.error_handler is None:
            return default
        try:
            error = self.error_handler(call, exc)
        except Exception:
            logger.exception("error_handler raised for method %r", call.method)
            return default
        if error is None:
            return default
        if not isinstance(error, JSONRPCError):
            logger.error(
                "error_handler returned %r for method %r, not a JSONRPCError or "
                "None; using the default error",
                error,
                call.method,
            )
            return default
        return error

    # -- internals ---------------------------------------------------------

    @property
    def _fallback_version(self) -> Version:
        return "2.0" if "2.0" in self.versions else "1.0"

    def _answer(
        self, parsed: Parsed, context: Mapping[str, Any] | None
    ) -> _Answer | list[_Answer] | None:
        if isinstance(parsed, list):
            answers = [self._answer_one(item, context) for item in parsed]
            return [a for a in answers if a is not None] or None
        return self._answer_one(parsed, context)

    def _answer_one(
        self, item: Call | Failure, context: Mapping[str, Any] | None
    ) -> _Answer | None:
        if isinstance(item, Failure):
            return (None, item)
        reply = self.call(item, context)
        return None if reply is None else (item.method, reply)

    def _render(self, answers: _Answer | list[_Answer] | None) -> bytes | None:
        if answers is None:
            return None
        if isinstance(answers, list):
            # Each reply on its own: one that can't be serialized doesn't
            # affect the others.
            return b"[" + b",".join(self._dump(*a) for a in answers) + b"]"
        return self._dump(*answers)

    def _dump(self, method: str | None, reply: Reply) -> bytes:
        wire = v1 if reply.version == "1.0" else v2
        try:
            return _as_bytes(self.serializer.dumps(wire.render(reply)))
        except Exception:
            logger.exception(
                "Could not serialize the reply of method %r (id=%r); sending "
                "Internal error",
                method,
                reply.id,
            )
        fallback = wire.render(Failure(reply.id, InternalError(), reply.version))
        try:
            return _as_bytes(self.serializer.dumps(fallback))
        except Exception:
            logger.exception("The serializer failed on an Internal error reply")
            return json.dumps(fallback).encode("utf-8")


def _as_bytes(data: bytes | str) -> bytes:
    return data.encode("utf-8") if isinstance(data, str) else data
