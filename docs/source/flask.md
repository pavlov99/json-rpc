# Flask

:::{note}
Flask is optional: json-rpc doesn't depend on it.
:::

## Add the endpoint

As a blueprint, which also adds a `/map` page listing the methods:

```python
from flask import Flask

from jsonrpc.backend.flask import api

app = Flask(__name__)
app.register_blueprint(api.as_blueprint(), url_prefix="/api/jsonrpc")
```

Or as a single view:

```python
app.add_url_rule("/api/jsonrpc", "api", api.as_view(), methods=["POST"])
```

`api` is a default instance. For several endpoints, or your own dispatcher, create one:

```python
from jsonrpc import Dispatcher
from jsonrpc.backend.flask import JSONRPCAPI

api = JSONRPCAPI(dispatcher=Dispatcher())
```

## Add methods

```python
@api.dispatcher.add_method
def add(a, b):
    return a + b
```

## Content type

Requests must have `Content-Type: application/json` (`application/json-rpc` and
`application/jsonrequest` are accepted too); others get HTTP 415. This also stops browsers
from calling the API from other sites without a CORS preflight. Most HTTP clients set the
header for you, for example `requests.post(url, json=payload)`.

To accept any content type (the behavior before 1.15.2):

```python
api = JSONRPCAPI(check_content_type=False)
```

:::{note}
Planned for 2.0 ([#151](https://github.com/pavlov99/json-rpc/issues/151),
[#171](https://github.com/pavlov99/json-rpc/issues/171)): the Flask adapter is rebuilt on a
generic WSGI adapter. The current backend keeps working in 2.x.
:::
