# Django

:::{note}
Django is optional: json-rpc doesn't depend on it.
:::

## Add the endpoint

```python
# urls.py
from django.urls import include, path

from jsonrpc.backend.django import api

urlpatterns = [
    path("api/jsonrpc/", include(api.urls)),
]
```

`api` is a default instance. For several endpoints, or your own dispatcher, create one:

```python
from jsonrpc import Dispatcher
from jsonrpc.backend.django import JSONRPCAPI

api = JSONRPCAPI(dispatcher=Dispatcher())
```

## Add methods

The Django `HttpRequest` is passed to every method as its `request` argument: first
positional argument when params are an array, keyword argument when they are an object. So
every method needs a `request` parameter, and can check the user and permissions:

```python
@api.dispatcher.add_method
def whoami(request):
    return request.user.get_username()
```

The endpoint accepts `POST` only (405 otherwise) and is exempt from Django's CSRF check, so
protect it with authentication suited to an API. Responses are JSON-RPC responses with
status 200; a request with only notifications gets an empty body.

## Method map

With `DEBUG = True`, or `JSONRPC_MAP_VIEW_ENABLED = True` in settings, `<endpoint>/map`
lists the registered methods and their docstrings as HTML.

:::{note}
Planned for 2.0
([#151](https://github.com/pavlov99/json-rpc/issues/151),
[#171](https://github.com/pavlov99/json-rpc/issues/171),
[#175](https://github.com/pavlov99/json-rpc/issues/175)): the Django adapter is rebuilt on
generic WSGI/ASGI adapters, methods get the request through `current_call()` instead of an
argument, and `/map` is replaced by OpenRPC `rpc.discover`. The current backend keeps
working in 2.x.
:::
