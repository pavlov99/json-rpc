# Errors

When a call fails, the client gets an error object with a `code`, a `message` and optional
`data`. In json-rpc, errors are exceptions: a method raises one and the client gets it.

## Raising errors in methods

```python
from jsonrpc import Dispatcher, errors

dispatcher = Dispatcher()


class InsufficientFundsError(errors.JSONRPCError):
    CODE = 1001
    MESSAGE = "Insufficient funds"


@dispatcher.add_method
def withdraw(account, amount):
    if amount <= 0:
        raise errors.InvalidParamsError(
            "amount must be positive", data={"amount": amount}
        )
    raise InsufficientFundsError(data={"balance": 0})
```

The client receives:

```json
{"jsonrpc": "2.0", "id": 1,
 "error": {"code": -32602, "message": "amount must be positive", "data": {"amount": 0}}}

{"jsonrpc": "2.0", "id": 2,
 "error": {"code": 1001, "message": "Insufficient funds", "data": {"balance": 0}}}
```

- **Predefined errors** take an optional message and data:
  `errors.InvalidParamsError("detail", data={...})`. Their code is fixed.
- **Application errors** are subclasses with their own `CODE` and default `MESSAGE`. Use
  codes outside -32768 to -32000, which the specification reserves.
- **One-off errors** don't need a class:
  `raise errors.JSONRPCError("Empty request", code=-32001)`.

Every error class ends in `Error`. Importing the module (`from jsonrpc import errors`) and
writing `errors.ParseError` avoids clashes with other libraries' `ParseError` or
`InternalError`; the names are also importable from `jsonrpc`.

## Predefined errors

| Class | Code | Message | When |
|---|---|---|---|
| `ParseError` | -32700 | Parse error | The request is not valid JSON. |
| `InvalidRequestError` | -32600 | Invalid Request | The JSON is not a valid request object. |
| `MethodNotFoundError` | -32601 | Method not found | No method with that name is registered. |
| `InvalidParamsError` | -32602 | Invalid params | The params don't match the method's signature, or the method raised it. |
| `InternalError` | -32603 | Internal error | The response could not be serialized, e.g. a result containing `NaN`. |
| `ServerError` | -32000 | Server error | Any other exception raised by a method. |

## Exceptions you don't handle

Any other exception raised by a method becomes `-32000 Server error`. A `TypeError` caused
by params that don't fit the method's signature becomes `-32602 Invalid params`; a
`TypeError` raised inside the method is a server error.

:::{warning}
With `JSONRPCResponseManager`, a server error's `data` contains the exception's type, args
and message, which may reveal internal details to clients. The {doc}`Server <server>`
sends none; its `error_handler` decides what clients see. With `JSONRPCResponseManager`,
catch exceptions whose messages may contain internals and raise a `JSONRPCError` with a
safe message.
:::

## 1.x names

The 1.x names in `jsonrpc.exceptions` are deprecated aliases of the same classes, so
`except` clauses and `isinstance` checks work with either name. See {doc}`migration` for
the full table.

## API

```{eval-rst}
.. automodule:: jsonrpc.errors
   :members:
```
