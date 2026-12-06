# Migrating from 1.x to 2.0

json-rpc 2.0 is in development; `pip install json-rpc` installs 1.15.x. This page lists
what has changed so far on the development version, and what is still planned. Code written
for 1.x is meant to keep working: if it doesn't, please
[open an issue](https://github.com/pavlov99/json-rpc/issues).

## Python version

2.0 requires **Python 3.10 or later** (CPython or PyPy). Older interpreters keep installing
1.15.x automatically, because pip reads each release's `Requires-Python`. 1.15.x gets bug
fixes on the [1.x branch](https://github.com/pavlov99/json-rpc/tree/1.x).

## Errors

Errors are exceptions now, and have new names. The 1.x names are the same classes and
keep working, so `except` clauses and `isinstance` checks match either name.

| 1.x name (`jsonrpc.exceptions`) | 2.0 name (`jsonrpc.errors`) |
|---|---|
| `JSONRPCError`, `JSONRPCException` | `JSONRPCError` |
| `JSONRPCParseError` | `ParseError` |
| `JSONRPCInvalidRequest` | `InvalidRequestError` |
| `JSONRPCMethodNotFound` | `MethodNotFoundError` |
| `JSONRPCInvalidParams` | `InvalidParamsError` |
| `JSONRPCInternalError` | `InternalError` |
| `JSONRPCServerError` | `ServerError` |
| `JSONRPCDispatchException(code, message, data)` | `JSONRPCError(message, data=..., code=...)` or a subclass |

What to change, when you're ready:

```python
# 1.x
from jsonrpc.exceptions import JSONRPCDispatchException

raise JSONRPCDispatchException(code=1001, message="Insufficient funds")

# 2.0
from jsonrpc import errors


class InsufficientFundsError(errors.JSONRPCError):
    CODE = 1001
    MESSAGE = "Insufficient funds"


raise InsufficientFundsError()
```

Behavior changes:

- `JSONRPCError(code, message, data)` with a **positional** code still works but emits a
  `DeprecationWarning`; pass `code=` by keyword. Arguments are now `(message, data, code)`.
- A message passed to a predefined error, such as `InvalidParamsError("detail")`, is used.
  1.x ignored it and always sent the default message.
- `error.data = None` removes the data member; 1.x kept the old value.
- `JSONRPCException`, a second base class in 1.x, is now `JSONRPCError`.

## Removed

| Removed | Use instead |
|---|---|
| `jsonrpc.six` | nothing: Python 2 support is in 1.15.x |
| `jsonrpc.utils.is_invalid_params_py2`, `is_invalid_params_py3` | `jsonrpc.utils.is_invalid_params` |
| `jsonrpc.PROJECT`, `jsonrpc.__project__` | the string `"jsonrpc"` |
| `setup.py` | `pyproject.toml` (only matters if you build from source) |

## Fixes that change behavior

- `@dispatcher.add_method()` with empty parentheses works as a decorator; it raised
  `AttributeError`.
- A JSON-RPC 1.0 request whose `params` isn't an array, or whose `method` isn't a string,
  gets `-32600 Invalid Request`; it raised `ValueError` (HTTP 500). Also fixed in 1.15.x.
- Methods named `rpc.*` can be registered and called, for extensions such as OpenRPC's
  `rpc.discover`. 1.x answered every `rpc.*` request with `-32600 Invalid Request`;
  unregistered ones now get `-32601 Method not found`.
- A result containing `NaN`, `Infinity` or `-Infinity` gets `-32603 Internal error`; it was
  sent as `NaN` / `Infinity`, which is not valid JSON. Also fixed in 1.15.x.

## Specification compliance

The new 2.0 API follows the specifications exactly. Where 1.x accepted non-compliant input,
the 2.0 API rejects it, while `JSONRPCResponseManager` and the 1.x backends keep the 1.x
behavior, so existing servers don't break on upgrade. Clients should send compliant
requests:

| Request | 1.x API | 2.0 API |
|---|---|---|
| `"params": null` (JSON-RPC 2.0) | treated as no params | `-32600 Invalid Request`; omit `params` instead |
| `"jsonrpc"` other than `"2.0"`, e.g. `"2"` | accepted | `-32600 Invalid Request` |
| Invalid JSON-RPC 1.0 request | `-32600 Invalid Request` reply | no reply; the connection is closed (HTTP 400), as the 1.0 specification requires |
| JSON-RPC 1.0 request | accepted | rejected unless 1.0 is enabled |

The 2.0 API is {doc}`the Server <server>`.

## The 2.0 Server

Available now: {doc}`server`. It is what `JSONRPCResponseManager` will be built on, with
pluggable serializers, an `error_handler`, a batch limit, signatures checked before the
call, no exception details sent to clients, and `current_call()` instead of `context_arg`
for a call's context.

## Planned

Still to come in 2.0, with deprecation warnings for the 1.x API they replace:

- **`JSONRPCResponseManager` rebuilt on the {doc}`Server <server>`**, keeping its 1.x
  behavior, including exception details in `error.data` (with a `DeprecationWarning`;
  the `Server` sends none) ([#149](https://github.com/pavlov99/json-rpc/issues/149)).
- **Native asyncio** ([#150](https://github.com/pavlov99/json-rpc/issues/150)).
- **WSGI and ASGI adapters**, with Django and Flask on top
  ([#171](https://github.com/pavlov99/json-rpc/issues/171),
  [#151](https://github.com/pavlov99/json-rpc/issues/151)); `/map` replaced by OpenRPC
  `rpc.discover` ([#175](https://github.com/pavlov99/json-rpc/issues/175),
  [#153](https://github.com/pavlov99/json-rpc/issues/153)).
- **Deprecation warnings** for the 1.x names, the global `jsonrpc.dispatcher` and
  `jsonrpc.version` ([#149](https://github.com/pavlov99/json-rpc/issues/149)).
