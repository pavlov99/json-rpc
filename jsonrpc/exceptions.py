"""JSON-RPC exceptions: 1.x names.

The error classes are defined in :mod:`jsonrpc.errors`; the names here are the
same classes (``JSONRPCInvalidParams is InvalidParams``), so ``except``
clauses and ``isinstance`` checks work with either name.

.. versionchanged: 2.0
  Error classes are Exception subclasses and can be raised directly.
"""

from typing import Any

from .errors import (
    InternalError,
    InvalidParams,
    InvalidRequest,
    JSONRPCError,
    MethodNotFound,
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

JSONRPCParseError = ParseError
JSONRPCInvalidRequest = InvalidRequest
JSONRPCMethodNotFound = MethodNotFound
JSONRPCInvalidParams = InvalidParams
JSONRPCInternalError = InternalError
JSONRPCServerError = ServerError


class JSONRPCException(Exception):
    """Base of the 1.x exceptions that are not error objects."""


class JSONRPCInvalidRequestException(JSONRPCException):
    """Request is not valid (raised while parsing)."""


class JSONRPCDispatchException(JSONRPCError, JSONRPCException):
    """Error raised by a method: ``JSONRPCDispatchException(code, message, data)``.

    .. versionchanged: 2.0
      A JSONRPCError itself; ``.error`` returns the exception. New code can
      raise ``JSONRPCError(message, data=..., code=...)`` or a subclass.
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
