from .manager import JSONRPCResponseManager
from .dispatcher import Dispatcher

# A string literal, so the build reads it without importing the package.
__version__ = version = "2.0.0.dev0"
__project__ = PROJECT = __name__

dispatcher = Dispatcher()

# lint_ignore=W0611,W0401
