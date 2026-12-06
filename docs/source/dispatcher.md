# Registering methods

A {class}`~jsonrpc.dispatcher.Dispatcher` maps JSON-RPC method names to Python callables.
It behaves like a dict: `dispatcher["add"] = add` works, as do `del`, `in` and `len`.

## With a decorator

```python
from jsonrpc import Dispatcher

dispatcher = Dispatcher()


@dispatcher.add_method  # registered as "add"
def add(a, b):
    return a + b


@dispatcher.add_method(name="math.multiply")  # registered under another name
def multiply(a, b):
    return a * b
```

The decorator returns the function unchanged, including its type for type checkers, so
it can still be called and tested directly.

## From objects and dicts

```python
dispatcher.add_object(calculator)  # public methods as "calculator.<name>"
dispatcher.add_dict({"sum": sum}, prefix="math")  # registered as "math.sum"
Dispatcher({"sum": sum})  # initial methods
```

`add_object` uses the lower-cased class name as the prefix. `add_class(cls)` does the same
after creating an instance with no arguments; prefer `add_object` with an instance you
created.

## Reserved `rpc.*` names

The JSON-RPC 2.0 specification reserves method names starting with `rpc.` "for
rpc-internal methods and extensions", such as OpenRPC's `rpc.discover`. Register an
extension by name:

```python
dispatcher.add_method(discover, name="rpc.discover")
```

Don't use the prefix for ordinary methods. `add_class` and `add_object` warn when a class
named `Rpc` or `RPC` would put its methods under `rpc.`; pass them to `add_dict` with
another prefix instead. A request for an unregistered `rpc.*` method gets
`-32601 Method not found`.

## Params and signatures

Params sent as an array are passed positionally, params sent as an object by name. If they
don't match the method's signature, the client gets `-32602 Invalid params`; a `TypeError`
raised *inside* the method is a server error instead (see {doc}`errors`).

## Context

`add_method(context_arg="ctx")` passes the `context` given to
{meth}`JSONRPCResponseManager.handle <jsonrpc.manager.JSONRPCResponseManager.handle>` to
the method as the `ctx` argument, with the current request under `ctx["request"]`. Each call
gets its own shallow copy, so methods can't change the caller's context or each other's.

```python
@dispatcher.add_method(context_arg="ctx")
def whoami(ctx):
    return ctx["user"]


JSONRPCResponseManager.handle(body, dispatcher, context={"user": "ada"})
```

:::{note}
`context_arg` is the 1.x way, used by `JSONRPCResponseManager`. With the 2.0
{doc}`Server <server>`, methods call `current_call()` instead (see
{ref}`call-context`). `context_arg` keeps working in 2.x.
:::

## The global `jsonrpc.dispatcher`

`from jsonrpc import dispatcher` gives a dispatcher shared by the whole process. Prefer your
own `Dispatcher()`: a shared registry lets unrelated code overwrite each other's methods. The
global will be deprecated in 2.0 and removed in 3.0
([#149](https://github.com/pavlov99/json-rpc/issues/149)).

## API

```{eval-rst}
.. autoclass:: jsonrpc.dispatcher.Dispatcher
   :members: add_method, add_object, add_dict, add_class, build_method_map
   :special-members: __init__
```
