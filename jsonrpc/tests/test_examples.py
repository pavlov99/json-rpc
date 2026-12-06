"""Run the files in examples/ (shown in the documentation) against each other.

examples/client.py talks to each example server through a stand-in for the
requests package, so no extra dependency is needed: requests.post is routed
to the Werkzeug app in-process, or to examples/stdlib_server.py over a real
socket on localhost.
"""

import contextlib
import importlib.util
import io
import json
import re
import sys
import threading
import types
import unittest
import urllib.request
from pathlib import Path

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


def load(name):
    """Import examples/<name>.py; the examples import each other by name."""
    sys.path.insert(0, str(EXAMPLES))
    try:
        spec = importlib.util.spec_from_file_location(
            f"_example_{name}", EXAMPLES / f"{name}.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(EXAMPLES))


def fake_requests(post):
    """A module with the requests.post(url, json=...).json() API."""

    class Response:
        def __init__(self, data):
            self._data = data

        def json(self):
            return self._data

    module = types.ModuleType("requests")
    module.post = lambda url, json: Response(post(json))
    return module


@unittest.skipUnless(EXAMPLES.is_dir(), "examples/ is only in a source checkout")
class TestExamples(unittest.TestCase):
    def setUp(self):
        # Fresh state for every test: the example methods keep balances.
        for name in ("methods", "requests"):
            self.addCleanup(sys.modules.pop, name, None)
            sys.modules.pop(name, None)

    def run_client(self, post):
        sys.modules["requests"] = fake_requests(post)
        load("client").main()

    def test_werkzeug_server(self):
        try:
            from werkzeug.test import Client
        except ImportError:
            self.skipTest("Werkzeug not installed")

        client = Client(load("server").application)

        def post(payload):
            response = client.post("/", json=payload)
            self.assertEqual(response.status_code, 200)
            return response.get_json()

        self.run_client(post)

        notification = {"jsonrpc": "2.0", "method": "echo", "params": [1]}
        self.assertEqual(client.post("/", json=notification).status_code, 204)

    def test_stdlib_server(self):
        server_module = load("stdlib_server")
        server = server_module.ThreadingHTTPServer(
            ("127.0.0.1", 0), server_module.JSONRPCHandler
        )
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = f"http://127.0.0.1:{server.server_address[1]}/"

        def post(payload):
            request = urllib.request.Request(
                url,
                data=json.dumps(payload).encode(),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(request, timeout=10) as response:
                self.assertEqual(response.status, 200)
                return json.loads(response.read())

        self.run_client(post)

        notification = urllib.request.Request(
            url,
            data=b'{"jsonrpc": "2.0", "method": "echo", "params": [1]}',
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(notification, timeout=10) as response:
            self.assertEqual(response.status, 204)


@unittest.skipUnless(EXAMPLES.is_dir(), "README.md is only in a source checkout")
class TestReadme(unittest.TestCase):
    def test_example(self):
        readme = (EXAMPLES.parent / "README.md").read_text()
        code = re.search(r"## Example\n\n```python\n(.*?)```", readme, re.S).group(1)
        expected = re.search(r"print\(response\.json\)  # (.*)", code).group(1)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            exec(compile(code, "README.md", "exec"), {})
        self.assertEqual(output.getvalue().strip(), expected)
