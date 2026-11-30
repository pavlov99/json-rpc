from .manager import JSONRPCResponseManager
from .dispatcher import Dispatcher

__all__ = ["Dispatcher", "JSONRPCResponseManager", "dispatcher"]

# A string literal, so the build reads it without importing the package.
__version__ = version = "2.0.0.dev0"

dispatcher = Dispatcher()

# lint_ignore=W0611,W0401
