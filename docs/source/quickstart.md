# Quickstart

## Install

```bash
pip install json-rpc
```

This installs the latest release, 1.15.x. To try the 2.0 development version from these
docs (Python 3.10+):

```bash
pip install "json-rpc @ git+https://github.com/pavlov99/json-rpc"
```

## Register methods

A {class}`~jsonrpc.dispatcher.Dispatcher` maps method names to Python callables:

```python
from jsonrpc import Dispatcher

dispatcher = Dispatcher()


@dispatcher.add_method
def add(a, b):
    return a + b


@dispatcher.add_method(name="greet")
def greeting(name, greeting="Hello"):
    return f"{greeting}, {name}!"
```

Params sent as an array are passed positionally (`"params": [1, 2]` calls `add(1, 2)`);
params sent as an object are passed by name (`"params": {"name": "Ada"}` calls
`greeting(name="Ada")`). See {doc}`dispatcher` for other ways to register methods.

## Handle requests

json-rpc does no I/O. Your transport receives a request body and sends back what
{meth}`JSONRPCResponseManager.handle <jsonrpc.manager.JSONRPCResponseManager.handle>`
returns:

```python
from jsonrpc import JSONRPCResponseManager


def on_request(body: bytes) -> str | None:
    response = JSONRPCResponseManager.handle(body, dispatcher)
    if response is None:
        return None  # only notifications: send nothing (HTTP: 204)
    return response.json
```

`handle` never raises for client input: invalid JSON, invalid requests, unknown methods,
wrong params and exceptions in methods all become JSON-RPC error responses. Over HTTP,
error responses are sent with status 200; the error is in the body.

## Return errors

Raise one of the errors in {mod}`jsonrpc.errors`, or your own subclass:

```python
from jsonrpc import errors


@dispatcher.add_method
def divide(a, b):
    if b == 0:
        raise errors.InvalidParamsError("b must not be 0", data={"b": b})
    return a / b
```

See {doc}`errors`.

## Next

- The 2.0 {doc}`Server <server>`: strict specification compliance, configurable
  serialization and error handling.

- A complete server and client, over Werkzeug or only the standard library:
  {doc}`examples`.
- Django or Flask: {doc}`django`, {doc}`flask`.
