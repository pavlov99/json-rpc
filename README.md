# json-rpc

[![Build Status](https://github.com/pavlov99/json-rpc/actions/workflows/tests.yml/badge.svg?branch=master)](https://github.com/pavlov99/json-rpc/actions/workflows/tests.yml)
[![Coverage Status](https://codecov.io/gh/pavlov99/json-rpc/branch/master/graph/badge.svg)](https://codecov.io/gh/pavlov99/json-rpc)
[![Documentation Status](https://readthedocs.org/projects/json-rpc/badge/?version=latest)](https://json-rpc.readthedocs.io/en/latest/?badge=latest)
[![Latest PyPI version](https://img.shields.io/pypi/v/json-rpc.svg)](https://pypi.org/project/json-rpc/)
[![Supported Python versions](https://img.shields.io/pypi/pyversions/json-rpc.svg)](https://pypi.org/project/json-rpc/)
[![Backers](https://opencollective.com/json-rpc/tiers/backer/badge.svg?label=backer&color=brightgreen)](https://opencollective.com/json-rpc)
[![Sponsors](https://opencollective.com/json-rpc/tiers/backer/badge.svg?label=sponsor&color=brightgreen)](https://opencollective.com/json-rpc)

> **This branch (master) is json-rpc 2.0, in development.** The released version is 1.15.x: see the [1.x branch](https://github.com/pavlov99/json-rpc/tree/1.x) for its code and README.
>
> After more than a decade of stable releases, json-rpc is being modernized:
>
> - **Python ≥ 3.10**, type hints, no vendored `six`
> - **Native asyncio** support, sharing one protocol core with the sync server
> - **Pluggable serialization** (`json`, `orjson`, CBOR, ...) and error hooks
> - **Safer defaults**: responses are always valid JSON-RPC, and internal exception details are no longer sent to clients
> - Stricter spec compliance (batches, ids, JSON-RPC 1.0 responses) and new adapters for Starlette/FastAPI and aiohttp
>
> Existing code will keep working: `JSONRPCResponseManager`, `Dispatcher` and the Django/Flask backends remain available through a compatibility layer.
> **1.15.x** remains the release line for Python 2.7 and Python 3 < 3.10 and will receive bug fixes.
>
> Design: [docs/design/v2.md](https://github.com/pavlov99/json-rpc/blob/master/docs/design/v2.md). Roadmap, progress and ways to help: [#155 Roadmap: json-rpc 2.0 modernization](https://github.com/pavlov99/json-rpc/issues/155).
> Feedback is very welcome.

A [JSON-RPC 2.0](https://www.jsonrpc.org/specification) and [JSON-RPC 1.0](https://www.jsonrpc.org/specification_v1) implementation for Python: no dependencies, and no transport of its own, so it works over HTTP, WebSockets, ZeroMQ, serial lines or anything else that carries bytes. Optional Django and Flask backends.

**Documentation:** <https://json-rpc.readthedocs.io> ([stable](https://json-rpc.readthedocs.io/en/stable/) for 1.15.x, [latest](https://json-rpc.readthedocs.io/en/latest/) for 2.0 in development)

## Install

```bash
pip install json-rpc
```

## Example

```python
from jsonrpc import Dispatcher, JSONRPCResponseManager, errors

dispatcher = Dispatcher()


@dispatcher.add_method
def add(a, b):
    return a + b


@dispatcher.add_method
def divide(a, b):
    if b == 0:
        raise errors.InvalidParamsError("b must not be 0")
    return a / b


response = JSONRPCResponseManager.handle(
    '{"jsonrpc": "2.0", "method": "add", "params": [1, 2], "id": 1}', dispatcher
)
print(response.json)  # {"result": 3, "id": 1, "jsonrpc": "2.0"}
```

Your transport (a web framework, a socket, a queue) passes the request body to `handle` and sends back `response.json`. Complete servers and a client are in [examples/](https://github.com/pavlov99/json-rpc/tree/master/examples) and the [documentation](https://json-rpc.readthedocs.io/en/latest/examples.html).

## Python support

| Version | Python | Status |
|---|---|---|
| 2.0 (`master`) | 3.10+ (CPython, PyPy) | in development |
| 1.15.x (`1.x`) | 2.7, 3.6+ (tested on 2.7, 3.6–3.14, PyPy) | bug fixes only |

pip reads each release's `Requires-Python`, so older interpreters keep installing the latest 1.15.x release automatically.

## Development

```bash
pip install pytest django flask   # Django and Flask tests are skipped if missing
make test
```

CI ([GitHub Actions](https://github.com/pavlov99/json-rpc/actions/workflows/tests.yml)) runs the tests on CPython 3.10–3.14 and PyPy 3.10/3.11, plus ruff, `mypy --strict`, the documentation build, and the tests against the built wheel. The 1.x branch is tested on Python 2.7 and 3.6–3.14. Contributions are welcome: see the [roadmap](https://github.com/pavlov99/json-rpc/issues/155) and the [2.0 design](https://github.com/pavlov99/json-rpc/blob/master/docs/design/v2.md).
