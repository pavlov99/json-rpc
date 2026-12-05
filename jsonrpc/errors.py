"""JSON-RPC errors: one exception hierarchy for servers and clients.

Methods raise these to return an error response::

    from jsonrpc import errors

    class InsufficientFundsError(errors.JSONRPCError):
        CODE = 1001
        MESSAGE = "Insufficient funds"

    @dispatcher.add_method
    def withdraw(amount):
        if amount <= 0:
            raise errors.InvalidParamsError(
                "amount must be positive", data={"amount": amount}
            )
        raise InsufficientFundsError(data={"balance": 0})

Naming: every class ends in ``Error`` (PEP 8). Importing the module, as
above, avoids clashes with other ``ParseError`` / ``InternalError`` classes;
the names are also importable from :mod:`jsonrpc`.

The deprecated 1.x names (``JSONRPCInvalidParams``,
``JSONRPCDispatchException``, ...) in :mod:`jsonrpc.exceptions` are these same
classes.

.. versionadded: 2.0
"""

import json
import warnings
from collections.abc import Callable
from typing import Any, ClassVar, TypeVar, overload

__all__ = [
    "InternalError",
    "InvalidParamsError",
    "InvalidRequestError",
    "JSONRPCError",
    "MethodNotFoundError",
    "ParseError",
    "ServerError",
]

E = TypeVar("E", bound="JSONRPCError")


def _restore(cls: type[E], fields: dict[str, Any]) -> E:
    """Rebuild an error without calling __init__ (pickle, copy)."""
    error = cls.__new__(cls)
    Exception.__init__(error, fields["message"])
    error._data = dict(fields)
    return error


class JSONRPCError(Exception):
    """Error object of a JSON-RPC response, raisable as an exception.

    ``code`` (int), ``message`` (str) and optional ``data`` are the members
    of the specification's error object. Subclasses fix ``code`` and give a
    default ``message`` with the ``CODE`` and ``MESSAGE`` class attributes;
    the code of such a subclass can't be overridden.

    Codes from -32768 to -32000 are reserved by the specification; the
    predefined errors below use them. Application errors use other codes.

    ``data=None`` means the error has no data member.

    .. versionchanged: 2.0
      Subclass of Exception. Arguments are ``(message, data, code)``; the
      1.x order ``JSONRPCError(code, message, data)`` with a positional int
      code still works and is deprecated. A message passed to a subclass
      replaces its default ``MESSAGE`` (1.x ignored it).
    """

    CODE: ClassVar[int | None] = None
    MESSAGE: ClassVar[str | None] = None

    # 1.x API, still used by the 1.x response models (removed in 3.0).
    serialize: ClassVar[Callable[..., str]] = staticmethod(json.dumps)
    deserialize: ClassVar[Callable[..., Any]] = staticmethod(json.loads)

    _data: dict[str, Any]

    @overload
    def __init__(
        self,
        message: str | None = None,
        data: Any = None,
        code: int | None = None,
    ) -> None: ...

    @overload
    def __init__(self, code: int, message: str, data: Any = None) -> None:
        """Deprecated 1.x order with a positional code."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        # Positional arguments are (message, data, code), or the deprecated
        # 1.x order (code, message, data) when the first one is an int.
        # Only positional arguments are reordered: a keyword message=1 is
        # an invalid message, not the 1.x order.
        if args and isinstance(args[0], int) and not isinstance(args[0], bool):
            warnings.warn(
                "JSONRPCError(code, message, data) with a positional code is "
                "deprecated; pass code= by keyword: "
                "JSONRPCError(message, data=..., code=...)",
                DeprecationWarning,
                stacklevel=2,
            )
            names: tuple[str, ...] = ("code", "message", "data")
        else:
            names = ("message", "data", "code")
        if len(args) > len(names):
            raise TypeError(
                f"{type(self).__name__}() takes at most {len(names)} "
                f"positional arguments ({len(args)} given)"
            )
        params = dict(zip(names, args, strict=False))
        for key in kwargs:
            if key not in names:
                raise TypeError(
                    f"{type(self).__name__}() got an unexpected keyword "
                    f"argument {key!r}"
                )
            if key in params:
                raise TypeError(
                    f"{type(self).__name__}() got multiple values for argument {key!r}"
                )
        params.update(kwargs)
        message = params.get("message")
        data = params.get("data")
        code = params.get("code")

        self._data = {}
        cls = type(self)
        self.code = cls.CODE if cls.CODE is not None else code  # type: ignore[assignment]
        self.message = message if message is not None else cls.MESSAGE  # type: ignore[assignment]
        self.data = data
        super().__init__(self.message)

    @property
    def code(self) -> int:
        return self._data["code"]  # type: ignore[no-any-return]

    @code.setter
    def code(self, value: int) -> None:
        if not isinstance(value, int) or isinstance(value, bool):
            raise ValueError(
                "Error code should be integer; pass code=..., or raise a "
                "subclass with a fixed code such as ServerError"
            )
        self._data["code"] = value

    @property
    def message(self) -> str:
        return self._data["message"]  # type: ignore[no-any-return]

    @message.setter
    def message(self, value: str) -> None:
        if not isinstance(value, str):
            raise ValueError("Error message should be string")
        self._data["message"] = value

    @property
    def data(self) -> Any:
        return self._data.get("data")

    @data.setter
    def data(self, value: Any) -> None:
        if value is not None:
            self._data["data"] = value
        else:
            self._data.pop("data", None)

    def __str__(self) -> str:
        return self.message

    def to_dict(self) -> dict[str, Any]:
        """The error object: ``code``, ``message`` and ``data`` if set."""
        return dict(self._data)

    def __repr__(self) -> str:
        fields = ", ".join(f"{key}={value!r}" for key, value in self._data.items())
        return f"{type(self).__name__}({fields})"

    def __reduce__(self) -> tuple[Any, ...]:
        return (_restore, (type(self), self._data))

    # 1.x API (removed in 3.0) -------------------------------------------

    @classmethod
    def from_json(cls: type[E], json_str: str | bytes) -> E:
        data = cls.deserialize(json_str)
        return cls(code=data["code"], message=data["message"], data=data.get("data"))

    @property
    def json(self) -> str:
        return self.serialize(self._data)


class ParseError(JSONRPCError):
    """Invalid JSON was received by the server."""

    CODE = -32700
    MESSAGE = "Parse error"


class InvalidRequestError(JSONRPCError):
    """The JSON sent is not a valid Request object."""

    CODE = -32600
    MESSAGE = "Invalid Request"


class MethodNotFoundError(JSONRPCError):
    """The method does not exist or is not available."""

    CODE = -32601
    MESSAGE = "Method not found"


class InvalidParamsError(JSONRPCError):
    """Invalid method parameters."""

    CODE = -32602
    MESSAGE = "Invalid params"


class InternalError(JSONRPCError):
    """Internal JSON-RPC error."""

    CODE = -32603
    MESSAGE = "Internal error"


class ServerError(JSONRPCError):
    """Implementation-defined server error (-32000 to -32099)."""

    CODE = -32000
    MESSAGE = "Server error"
