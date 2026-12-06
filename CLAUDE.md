# CLAUDE.md

Guidance for working in this repository. Findings below were verified on 2026-11-09
against `master` at 973fae4 (release 1.15.0).

## What this is

`json-rpc` (PyPI) / `jsonrpc` (import name): a zero-dependency, transport-agnostic
implementation of the JSON-RPC 1.0 and 2.0 protocols, with optional Django and Flask
adapters. Users bring their own transport (HTTP, ZeroMQ, serial, raw TCP...).

Public API that users depend on — keep it backward compatible:
- `jsonrpc.JSONRPCResponseManager.handle(request_str, dispatcher, context=None)`
- `jsonrpc.Dispatcher` and the module-level `jsonrpc.dispatcher` singleton,
  `@dispatcher.add_method`, `add_method(name=..., context_arg=...)`,
  `add_object`, `add_class`, `add_dict(prefix=...)`
- `jsonrpc.exceptions.JSONRPCDispatchException(code, message, data)`
- `jsonrpc.backend.django.api.urls`, `jsonrpc.backend.flask.api.as_blueprint()`
- `JSONRPC20Request`, `JSONRPC20Response`, `JSONRPC10Request`, ... in `jsonrpc.jsonrpc1/2`

## Commands

```bash
pip install pytest django flask   # optional backends; their tests skip if missing
make test                         # = DJANGO_SETTINGS_MODULE=... python -m pytest -q
```

Lint and type checks (CI pins the versions):

```bash
pip install ruff==0.17.6 mypy==2.4.1
ruff check . && ruff format --check .
mypy                              # strict; settings in pyproject.toml
```

No tox: the interpreter matrix runs only in GitHub Actions (`.github/workflows/tests.yml`),
each in its official Docker image with the newest pytest/Django/Flask that support it.
On `master`: CPython 3.10–3.14, PyPy 3.10/3.11, plus `lint (ruff)`, `typecheck (mypy)` and
a `package` job that builds the sdist/wheel, runs `twine check` and tests the installed
wheel. The `1.x` branch keeps the old matrix (CPython 2.7, 3.6–3.14, PyPy 2.7/3.11). Keep
dev/test dependencies minimal: the library itself has zero runtime dependencies.

Docs: Markdown (MyST) pages in `docs/source/`, built with Sphinx and the Furo theme on Read the
Docs (`.readthedocs.yaml`). `pip install -r docs/requirements.txt && make docs` builds them with
warnings as errors, like the `docs (sphinx)` CI job. In Markdown pages, autodoc directives
must be wrapped in a ```` ```{eval-rst} ```` block; otherwise their output appears as literal
text without any warning (CI checks for this). Docstrings: Google style (napoleon), with
examples as doctests (`jsonrpc/tests/test_docstrings.py` runs them). `examples/*.py` and the
README example are run by `jsonrpc/tests/test_examples.py`; the docs include the example
files with `literalinclude`, so keep them working. Docs describe master: mark anything not
yet implemented as *planned* with its issue link. The `1.x` branch keeps its `.rst` docs.

Typing: new modules must pass `mypy --strict`. 1.x modules that 2.0 replaces are listed in
the `[[tool.mypy.overrides]]` block of `pyproject.toml`; remove a module from that list when
it is rewritten. `git blame` skips formatting commits listed in `.git-blame-ignore-revs`.

## Layout

| File | Role |
|---|---|
| `jsonrpc/manager.py` | `JSONRPCResponseManager`: parse → dispatch → build response. All classmethods, no instance config. |
| `jsonrpc/dispatcher.py` | `Dispatcher(MutableMapping)`: method registry + `context_arg_for_method` |
| `jsonrpc/jsonrpc.py` | `JSONRPCRequest.from_data`: picks 1.0 vs 2.0 by presence of `"jsonrpc"` key |
| `jsonrpc/jsonrpc1.py`, `jsonrpc2.py` | Request/Response models: `_data` dict + validating property setters + `.json` |
| `jsonrpc/base.py` | Shared base request/response classes |
| `jsonrpc/errors.py` | 2.0 error hierarchy: `JSONRPCError(Exception)` + `ParseError`, `InvalidRequestError`, `MethodNotFoundError`, `InvalidParamsError`, `InternalError`, `ServerError` (`CODE`/`MESSAGE` class constants). Methods raise them. |
| `jsonrpc/models.py` | 2.0 models: frozen `Call`, `Result`, `Failure` dataclasses, `NO_ID` (notification marker) |
| `jsonrpc/v2.py` | 2.0 wire format: `parse(data)` (never raises, per-element batch errors) and `render(reply) -> dict`. Not used by the manager until step 5. |
| `jsonrpc/server.py` | 2.0 `Server`: `handle(payload) -> Response(body, close)` = `parse` → `dispatch` → `render`; binds params to cached signatures before calling; `error_handler`; batch limit |
| `jsonrpc/context.py` | `current_call()` → `CallContext` (call + read-only transport context), set by the `Server` around each method call via a `ContextVar`; `use_call()` for tests |
| `jsonrpc/serializers.py` | `Serializer` protocol and the strict `JSONSerializer` (rejects NaN/Infinity both ways) |
| `jsonrpc/v1.py` | 1.0 wire format: `parse(data)` (method/params/id required, params an array, any JSON id, `null` id = notification, no batches) and `render(reply)` (both `result` and `error`). |
| `jsonrpc/exceptions.py` | 1.x names: aliases of the `errors` classes, `JSONRPCDispatchException` (a `JSONRPCError` subclass), `JSONRPCInvalidRequestException` (parse signal) |
| `jsonrpc/utils.py` | `JSONSerializable`, `DatetimeDecimalEncoder`, `is_invalid_params` (signature bind), `render_method_map` |
| `jsonrpc/backend/{django,flask}.py` | Framework adapters + `/map` docstring view |

## Known defects (reproduced)

Fix these with a regression test each. Spec: https://www.jsonrpc.org/specification

1. ~~**Batch with one invalid element** (`[{valid}, 1]`) returns a single `Invalid Request`;
   spec requires one error per invalid element and valid calls still executed.~~ Fixed in
   #179 (per-element parsing; `JSONRPC20BatchRequest.invalid_responses`).
2. ~~**`TypeError` inside a method is misreported as Invalid params** for bound methods
   (`utils.is_invalid_params` returns True whenever `not inspect.isfunction(func)`) and for
   `*args, **kwargs` functions (issue #47). Correct approach:
   `inspect.signature(f).bind(...)` *before* calling; bind failure → -32602, anything raised
   afterwards → -32000.~~ Fixed in #165 (`Signature.bind` after the TypeError, keeping the
   original message).
3. ~~**Serialization happens outside the error boundary.** The manager returns objects;
   `.json` is called later by the caller. Non-serializable results or exception args (#46)
   raise `TypeError` → HTTP 500 instead of a JSON-RPC error.~~ Fixed for 1.x in #166
   (fallback in `.json`); the 2.0 core still moves serialization into `render`.
4. **`rpc.*` method names rejected in the request model** (`jsonrpc2.py` method setter), so
   OpenRPC `rpc.discover` can never be served (#119, PR #120). This is server policy and
   belongs in dispatch, not parsing.
5. ~~**id validation**: float ids rejected (spec allows Numbers); `true`/`false` accepted
   because `bool` is an `int` subclass.~~ Fixed in #161.
6. ~~**`context_arg` mutates state**: writes the context into `request.params` (since
   `request.kwargs` returns the params dict itself) and sets `context["request"]` on the
   caller's dict, shared across a batch (`manager.py` `_get_responses`).~~ Fixed in #163.
7. ~~**JSON-RPC 1.0 responses omit `"error": null` / `"result": null`** (#113); 1.0 requires
   both.~~ Fixed in #164.
8. **Exception details leak to clients**: every unhandled exception's type, args and message
   are returned in `error.data`. No way to disable or redact. Security concern.
9. ~~`error` setters do `self._data.pop('value', None)` — typo for `'result'`
   (`jsonrpc1.py`, `jsonrpc2.py`).~~ Fixed in #162.
10. Notifications swallow errors silently with no hook (#124); no hook to map exceptions to
    transport status, e.g. HTTP 401 (#118).
11. Backends: `response.serialize` monkeypatched per instance; Django injects `HttpRequest`
    into params (forces a `request` arg on every method; replaced by `current_call()`, #170)
    and has no content-type check. Fixed in #169/#178: double parsing, Flask
    `check_content_type` (415), `/map` escaping, unused imports, Django `None` body for
    notifications, Django `[]` params → `{}`.
12. ~~`jsonrpc.py` and `jsonrpc2.py` begin with a UTF-8 BOM.~~ Fixed in #158.
13. ~~Packaging: `setup.py` imports the package to read the version.~~ Fixed on master in #141:
    `pyproject.toml` (setuptools backend), version as a string literal in `jsonrpc/__init__.py`
    read via `attr`, no universal wheel. `1.x` keeps `setup.py`.

## Roadmap

Tracked publicly in https://github.com/pavlov99/json-rpc/issues/155 (pinned), with milestones
`1.15.x maintenance` (phases 0–1: #128, #133–#140, #47, #113, #46) and `2.0.0`
(phases 2–5: #141–#154, #170–#175, #119, #116, #59, #40, #118, #124). Reference the issue in
commits/PRs (`Fixes #N`) and tick the box in #155 when done.

**2.0 is developed on `master`** (no long-lived `v2` branch) once 1.15.2 is released and the
`1.x` maintenance branch is created from it; 1.15.x fixes then target `1.x`. The step-by-step
plan is in `docs/design/v2.md`.

## Architectural direction

Full design, decisions and open questions: `docs/design/v2.md`. Summary:
- **Keep**: zero runtime dependencies, transport-agnostic core, the `Dispatcher` decorator API,
  and `JSONRPCResponseManager.handle(...)` as a compatibility shim.
- **Sans-IO core**: `parse(bytes|str) -> list[Call | ErrorReply]` (never raises, per-element
  batch errors) → `dispatch` / `adispatch` (sync and async share everything except the
  invocation line) → `render(replies, serializer) -> bytes | None` (serialization inside the
  error boundary, with a safe fallback error).
- **`Server`** (`jsonrpc/server.py`, done in 4a): holds the methods, a serializer (`loads`/
  `dumps`; must produce valid JSON or raise; json, orjson, CBOR — #27, #94), `versions`,
  `error_handler(call, exc) -> JSONRPCError | None`, and `max_batch_size`. `handle()` returns
  a `Response(body, close)`. No `expose_exception_details` flag: details are never sent by
  default, and developers decide through `error_handler`.
- **Single exception hierarchy** (done, #146): error classes are `Exception` subclasses
  carrying code/message/data, so users can `raise InvalidParamsError(...)` or define app errors
  (#40). Arguments are `(message, data, code)`; the 1.x positional order is deprecated.
- **Models** become frozen dataclasses; validation lives in `parse`, not property setters.
  A response is `Result` or `Failure` (two types); notifications use a `NO_ID` marker; `id`,
  not `_id`; batches are plain lists.
- **JSON-RPC 1.0 and 2.0** are separate wire-format modules (`v1.py`, `v2.py`) with no shared
  base classes; 1.0 is opt-in (#172).
- **Signatures** are computed at registration and params bound before the call.
- **Call context** via a `contextvars` `current_call()` (#170); `context_arg` is compat only.
- **Adapters**: generic WSGI and ASGI (#171); Django/Flask helpers are thin layers on top.
- **Compat layer** (#149) is required for all of 2.x: the 1.x test suite is kept as its tests.
- Async lives in this package (separate module, shared core) rather than the `ajsonrpc` fork.
  Most-requested feature since 2015 (#30, #87, #116, #127, #129); previous PRs were rejected
  for copy-pasting the manager — do not repeat that.

## Python support policy

- **1.15.x**: final line for Python 2.6/2.7 and 3.x < 3.10. Bug fixes only; must stay
  py2-compatible (no f-strings, no type annotations, keep `six`).
- **2.0**: `requires-python >= 3.10`. Drop `six.py`, `is_invalid_params_py2`, `__future__`
  imports, `collections` fallbacks. Use type hints + `py.typed`, dataclasses, `pyproject.toml`,
  GitHub Actions matrix 3.10–3.14 + PyPy with current Django/Flask.
  pip honors `requires-python`, so old interpreters keep resolving to 1.15.x.

## Conventions

- Every behavior fix needs a regression test under `jsonrpc/tests/`.
- Behavior changes visible to clients (error codes, response shape, exposed data) must be
  noted in `changelog` and called out as breaking where applicable.
- Commit message prefixes used in history: `FIX:`, `REF:`, `REL:`, `ADD:`, `DOC:`.
