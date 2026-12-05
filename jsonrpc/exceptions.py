"""JSON-RPC exceptions: deprecated 1.x names.

The error classes are defined in :mod:`jsonrpc.errors`; use those names in new
code. The names here are the same classes (``JSONRPCInvalidParams is
InvalidParamsError``), so ``except`` clauses and ``isinstance`` checks work with
either name. They are kept for all of 2.x and removed in 3.0.

=================================  ======================================
1.x name                           Use instead
=================================  ======================================
``JSONRPCError``                   ``jsonrpc.errors.JSONRPCError``
``JSONRPCException``               ``jsonrpc.errors.JSONRPCError``
``JSONRPCParseError``              ``jsonrpc.errors.ParseError``
``JSONRPCInvalidRequest``          ``jsonrpc.errors.InvalidRequestError``
``JSONRPCMethodNotFound``          ``jsonrpc.errors.MethodNotFoundError``
``JSONRPCInvalidParams``           ``jsonrpc.errors.InvalidParamsError``
``JSONRPCInternalError``           ``jsonrpc.errors.InternalError``
``JSONRPCServerError``             ``jsonrpc.errors.ServerError``
``JSONRPCDispatchException``       ``jsonrpc.errors.JSONRPCError`` (or a subclass)
=================================  ======================================

.. versionchanged: 2.0
  Error classes are Exception subclasses and can be raised directly.
  JSONRPCException, which was a second base class, is now JSONRPCError.
"""

from typing import Any

from .errors import (
    InternalError,
    InvalidParamsError,
    InvalidRequestError,
    JSONRPCError,
    MethodNotFoundError,
    ParseError,
    ServerError,
)

__all__ = [
    "JSONRPCDispatchException",
    "JSONRPCError",
    "JSONRPCException",
    "JSONRPCInternalError",
    "JSONRPCInvalidParams",
    "JSONRPCInvalidRequest",
    "JSONRPCInvalidRequestException",
    "JSONRPCMethodNotFound",
    "JSONRPCParseError",
    "JSONRPCServerError",
]

JSONRPCException = JSONRPCError
JSONRPCParseError = ParseError
JSONRPCInvalidRequest = InvalidRequestError
JSONRPCMethodNotFound = MethodNotFoundError
JSONRPCInvalidParams = InvalidParamsError
JSONRPCInternalError = InternalError
JSONRPCServerError = ServerError


class JSONRPCInvalidRequestException(InvalidRequestError):
    """Raised by the 1.x request parsers for an invalid request.

    .. versionchanged: 2.0
      An InvalidRequestError (code -32600); the parser in 2.0 returns errors
      instead of raising them.
    """


class JSONRPCDispatchException(JSONRPCError):
    """Error raised by a method: ``JSONRPCDispatchException(code, message, data)``.

    .. versionchanged: 2.0
      A JSONRPCError itself; ``.error`` returns the exception. New code raises
      ``JSONRPCError(message, data=..., code=...)`` or a subclass.
    """

    def __init__(
        self,
        code: int | None = None,
        message: str | None = None,
        data: Any = None,
        *args: Any,
        **kwargs: Any,
    ) -> None:
        super().__init__(message=message, data=data, code=code)

    @property
    def error(self) -> JSONRPCError:
        """The error object (1.x API); the exception itself."""
        return self
