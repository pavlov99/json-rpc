# json-rpc

A [JSON-RPC 2.0](https://www.jsonrpc.org/specification) and
[JSON-RPC 1.0](https://www.jsonrpc.org/specification_v1) implementation for Python: no
dependencies, and no transport of its own, so it works over HTTP, WebSockets, ZeroMQ,
serial lines or anything else that carries bytes.

:::{important}
**These docs describe json-rpc 2.0, in development on the `master` branch.**
`pip install json-rpc` installs the released **1.15.x** line, documented under the
[stable](https://json-rpc.readthedocs.io/en/stable/) version of these docs. Code written
for 1.x keeps working in 2.0; see {doc}`migration`. Roadmap and progress:
[#155](https://github.com/pavlov99/json-rpc/issues/155).
:::

```python
from jsonrpc import Dispatcher, JSONRPCResponseManager

dispatcher = Dispatcher()


@dispatcher.add_method
def add(a, b):
    return a + b


response = JSONRPCResponseManager.handle(
    '{"jsonrpc": "2.0", "method": "add", "params": [1, 2], "id": 1}', dispatcher
)
print(response.json)  # {"result": 3, "id": 1, "jsonrpc": "2.0"}
```

## Features

- **Spec compliant:** every example in both specifications is a test, including batches,
  notifications and error responses.
- **No dependencies**, and no I/O: bring your own transport.
- **Errors are exceptions:** a method raises `InvalidParamsError` or an application error
  class, and the client gets that error. See {doc}`errors`.
- **Typed:** type hints and a `py.typed` marker for mypy and other type checkers.
- **Optional Django and Flask backends.**
- **Python 3.10+** (CPython and PyPy) for 2.0; Python 2.7 and 3.6+ for 1.15.x.

```{toctree}
:caption: Guides
:maxdepth: 2

quickstart
server
dispatcher
errors
django
flask
examples
```

```{toctree}
:caption: json-rpc 2.0
:maxdepth: 2

principles
migration
```

```{toctree}
:caption: Reference
:maxdepth: 2

api
changelog
```

## Project

- Source code: <https://github.com/pavlov99/json-rpc>
- Issue tracker: <https://github.com/pavlov99/json-rpc/issues>
- 2.0 design (for contributors):
  [docs/design/v2.md](https://github.com/pavlov99/json-rpc/blob/master/docs/design/v2.md)
