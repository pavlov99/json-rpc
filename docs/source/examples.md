# Examples

Complete, runnable examples from the
[`examples/`](https://github.com/pavlov99/json-rpc/tree/master/examples) folder. The test
suite runs the client against both servers, so they stay correct.

## Methods

Shared by both servers: plain functions, a custom name, and errors raised by a method.

```{literalinclude} ../../examples/methods.py
:language: python
```

## Server with the standard library

No dependencies at all: `http.server` receives the request, and the 2.0
{doc}`Server <server>` handles it.

```{literalinclude} ../../examples/stdlib_server.py
:language: python
```

## Server with Werkzeug

Using the 1.x API, `JSONRPCResponseManager`:

```{literalinclude} ../../examples/server.py
:language: python
```

## Client with requests

Calls with positional and named params, error responses, and a batch with a notification.

```{literalinclude} ../../examples/client.py
:language: python
```

Run a server, then the client, from the `examples/` folder:

```bash
python stdlib_server.py   # or: python server.py
python client.py          # in another terminal
```
