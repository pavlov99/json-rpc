from .dispatcher import Dispatcher
from .errors import (
    InternalError,
    InvalidParams,
    InvalidRequest,
    JSONRPCError,
    MethodNotFound,
    ParseError,
    ServerError,
)
from .manager import JSONRPCResponseManager

__all__ = [
    "Dispatcher",
    "InternalError",
    "InvalidParams",
    "InvalidRequest",
    "JSONRPCError",
    "JSONRPCResponseManager",
    "MethodNotFound",
    "ParseError",
    "ServerError",
    "dispatcher",
]

# A string literal, so the build reads it without importing the package.
__version__ = version = "2.0.0.dev0"

dispatcher = Dispatcher()

# lint_ignore=W0611,W0401
