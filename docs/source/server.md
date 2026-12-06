# The 2.0 Server

{class}`~jsonrpc.server.Server` is the 2.0 way to serve JSON-RPC. It follows the
specification exactly, sends no internal exception details to clients, and lets you
configure serialization, error handling and limits. {class}`JSONRPCResponseManager
<jsonrpc.manager.JSONRPCResponseManager>` keeps working; see {doc}`migration`.

```python
from jsonrpc import Dispatcher, Server

dispatcher = Dispatcher()


@dispatcher.add_method
def add(a, b):
    return a + b


server = Server(dispatcher)

response = server.handle(
    b'{"jsonrpc": "2.0", "method": "add", "params": [1, 2], "id": 1}'
)
response.body  # b'{"jsonrpc": "2.0", "result": 3, "id": 1}'
response.close  # False
```

## Connecting a transport

`handle` takes the request body (`bytes` or `str`), never raises on client input, and
returns a {class}`~jsonrpc.server.Response`:

| `response` | What the transport does | HTTP |
|---|---|---|
| `body` is bytes | send it | 200, `Content-Type: application/json` |
| `body` is None | send nothing: the request had only notifications | 204 |
| `close` is True | close the connection: an invalid JSON-RPC 1.0 request | 400 |

For example, with only the standard library (this file is in
[`examples/`](https://github.com/pavlov99/json-rpc/tree/master/examples) and is tested):

```{literalinclude} ../../examples/stdlib_server.py
:language: python
:start-at: from http.server
```

(call-context)=
## Call context

{func}`~jsonrpc.context.current_call` gives a method the call it is running for, and the
transport's data for the request, without an extra argument:

```python
from jsonrpc import current_call


@dispatcher.add_method
def whoami():
    return current_call().context["user"]


response = server.handle(body, context={"user": request.user})
```

`current_call()` returns a {class}`~jsonrpc.context.CallContext` with the `method`, `args`,
`kwargs` and `id` of the call, and the `context` passed to `handle`, read-only. It is set
for each call, including each call in a batch, and in the `error_handler`; it works across
threads. Outside a call it raises `LookupError`. To call such a method directly, for
example in a test, use {func}`~jsonrpc.context.use_call`:

```python
from jsonrpc import use_call
from jsonrpc.models import Call

with use_call(Call("whoami"), context={"user": "ada"}):
    assert whoami() == "ada"
```

## Params

Params are checked against the method's signature **before** the method runs. If they
don't fit, the client gets `-32602 Invalid params` (the message says why) and the method
isn't called. A `TypeError` raised *inside* the method is a server error like any other.

A decorator that changes a method's signature must set `__signature__`, or use
`functools.wraps` when it doesn't change the signature.

## Errors

- A method raises {doc}`an error <errors>` to send it: `raise errors.InvalidParamsError(...)`.
- Any other exception is logged with its traceback, and the client gets
  `-32000 Server error` **without** details: exception messages often contain internal
  information.

`error_handler` decides what to send instead. It is called with the
{class}`~jsonrpc.models.Call` and the exception whenever a method raises, including for
notifications, and returns a {class}`~jsonrpc.errors.JSONRPCError` to send, or None to keep
the default:

```python
from jsonrpc import errors


class NotFoundError(errors.JSONRPCError):
    CODE = 404
    MESSAGE = "Not found"


def error_handler(call, exc):
    if isinstance(exc, LookupError):
        return NotFoundError()
    metrics.increment("rpc.errors", tags={"method": call.method})
    return None  # the default error


server = Server(dispatcher, error_handler=error_handler)
```

Uses: mapping your exceptions to JSON-RPC errors, logging and alerting, metrics, noticing
failed notifications (which have no response), and adding a trace id to `data` so a user's
report can be matched to your logs. If the handler raises or returns something else, the
default error is sent and the problem is logged.

:::{warning}
During development it can help to send exception details to clients. Don't leave this on
in production:

```python
def expose_details(call, exc):  # development only
    return errors.ServerError(data={"type": type(exc).__name__, "message": str(exc)})
```
:::

## JSON

The default {class}`~jsonrpc.serializers.JSONSerializer` uses the standard library and is
strict: `NaN` and `Infinity`, which Python's `json` accepts but which aren't valid JSON,
are a `-32700 Parse error` in requests and a `-32603 Internal error` in results.
`JSONSerializer(default=...)` serializes other types, as in {func}`json.dumps`:

```python
Server(dispatcher, serializer=JSONSerializer(default=lambda o: o.isoformat()))
```

Any object with `loads(payload)` and `dumps(obj) -> bytes` works as a serializer, for
example one using `orjson`. It must produce valid JSON or raise: a reply that can't be
serialized becomes `-32603 Internal error` for its id, and the log names the method.

## Limits

A batch with more than `max_batch_size` requests (default 100) gets a single
`-32600 Invalid Request`, with `data` stating the limit, and none of its calls run.
`max_batch_size=None` disables the limit. *(planned)* Request size limits come with the
HTTP adapters ([#171](https://github.com/pavlov99/json-rpc/issues/171)).

## JSON-RPC 1.0

1.0 is off by default, so a 2.0 request that forgets `"jsonrpc"` gets an Invalid Request
instead of being handled under 1.0 rules. Enable it with `versions={"1.0", "2.0"}`. As
the 1.0 specification requires, an invalid 1.0 request gets no response: `response.close`
is True.

## Custom transports

`handle` is three steps you can call yourself: {meth}`~jsonrpc.server.Server.parse`,
{meth}`~jsonrpc.server.Server.dispatch` and {meth}`~jsonrpc.server.Server.render`.

*(planned)* Async methods ([#150](https://github.com/pavlov99/json-rpc/issues/150)), and
adapters for WSGI, ASGI, Django and Flask that pass the framework's request as context
([#171](https://github.com/pavlov99/json-rpc/issues/171)).
