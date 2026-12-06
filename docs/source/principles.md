# Principles

json-rpc 2.0 keeps what made 1.x useful and rebuilds the internals around a few rules. Each
change in 2.0 is checked against them. The full design, for contributors, is in
[docs/design/v2.md](https://github.com/pavlov99/json-rpc/blob/master/docs/design/v2.md).

## Follow the specification exactly

The [JSON-RPC 2.0](https://www.jsonrpc.org/specification) and
[1.0](https://www.jsonrpc.org/specification_v1) specifications are the reference, and every
example in them is a test. The 2.0 API has no options to accept non-compliant input: a
request the specification calls invalid gets the specification's error. Where 1.x was more
lenient, only the 1.x API keeps that behavior (see {doc}`migration`).

## No dependencies, no I/O

json-rpc turns request bytes into calls and replies into response bytes. It doesn't open
sockets, run servers or depend on any package, so it works with any transport and any
framework. Framework support lives in small, optional adapters.

## Safe by default

- Client input never crashes the server: invalid JSON, invalid requests, unknown methods,
  exceptions in methods and results that can't be serialized all become JSON-RPC error
  responses, never an HTTP 500. (The one exception is the specification's own: an invalid
  JSON-RPC 1.0 request closes the connection.)
- Responses are always valid JSON: ids such as `NaN` are rejected, and a result containing
  `NaN` or `Infinity`, which Python's `json` module would write as invalid literals, becomes
  `-32603 Internal error`.
- The {doc}`Server <server>` sends no internal exception details to clients: they go to
  the log, and the developer decides what clients see. Batch sizes are limited.
  *(planned)* Request sizes are limited by the HTTP adapters
  ([#171](https://github.com/pavlov99/json-rpc/issues/171)).

## Errors are exceptions

Methods report failures by raising `InvalidParamsError`, an application error class, or
`JSONRPCError` itself. There is one hierarchy, and every class name ends in `Error`. See
{doc}`errors`.

## Immutable data, validation in one place

Parsing a request produces immutable `Call` objects and replies are `Result` or `Failure`
objects ({mod}`jsonrpc.models`). All validation happens once, in the wire-format modules
{mod}`jsonrpc.v2` and {mod}`jsonrpc.v1`, which never raise on client input. JSON-RPC 1.0
and 2.0 are separate modules with no shared base classes, because they share almost nothing
on the wire.

## One core for sync and async

*(planned, [#150](https://github.com/pavlov99/json-rpc/issues/150))* The synchronous and
asynchronous servers share parsing, dispatch and rendering; only awaiting a method's result
differs.

## Typed

The package ships type hints and a `py.typed` marker, and is checked with `mypy --strict`.
`@dispatcher.add_method` keeps a function's signature for type checkers.

## Old code keeps working

Code written for 1.x runs on 2.0 unchanged. `JSONRPCResponseManager`, `Dispatcher`, the
1.x model and error names, and the Django and Flask backends stay available for all of 2.x,
with deprecation warnings where a new API replaces them, and are removed in 3.0. The 1.x
test suite runs as the compatibility test suite.
