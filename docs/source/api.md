# API reference

## 1.x API

The API that servers use today. It stays available for all of 2.x.

```{eval-rst}
.. autoclass:: jsonrpc.manager.JSONRPCResponseManager
   :members: handle, handle_request, parse_request
```

{class}`~jsonrpc.dispatcher.Dispatcher` is documented in {doc}`dispatcher`, and the errors
in {doc}`errors`.

## 2.0 Server

New in 2.0; see {doc}`server`.

```{eval-rst}
.. autoclass:: jsonrpc.server.Server
   :members: handle, parse, dispatch, render, call

.. autoclass:: jsonrpc.server.Response
   :members:

.. automodule:: jsonrpc.serializers
   :members:

.. automodule:: jsonrpc.context
   :members:
```

## 2.0 wire formats and models

New in 2.0. They parse and render requests and responses for the {doc}`server`.

```{eval-rst}
.. automodule:: jsonrpc.models
   :members:

.. automodule:: jsonrpc.v2
   :members:

.. automodule:: jsonrpc.v1
   :members:
```

## 1.x names

```{eval-rst}
.. automodule:: jsonrpc.exceptions
   :members: JSONRPCDispatchException, JSONRPCInvalidRequestException
```

## Backends

```{eval-rst}
.. autoclass:: jsonrpc.backend.django.JSONRPCAPI
   :members:

.. autoclass:: jsonrpc.backend.flask.JSONRPCAPI
   :members:
```
