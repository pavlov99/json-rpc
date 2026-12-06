"""current_call(): the call a method is running for (#170)."""

import json
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor

from ..context import CallContext, current_call, use_call
from ..dispatcher import Dispatcher
from ..models import NO_ID, Call
from ..server import Server


def body(method, params=None, id=1):
    data = {"jsonrpc": "2.0", "method": method}
    if params is not None:
        data["params"] = params
    if id is not NO_ID:
        data["id"] = id
    return json.dumps(data)


class TestCurrentCall(unittest.TestCase):
    def setUp(self):
        self.seen = []
        self.dispatcher = Dispatcher()

        @self.dispatcher.add_method
        def record(*args, **kwargs):
            self.seen.append(current_call())
            return "ok"

        @self.dispatcher.add_method
        def whoami():
            return current_call().context["user"]

        self.server = Server(self.dispatcher)

    def result(self, request, context=None):
        return json.loads(self.server.handle(request, context=context).body)

    def test_inside_a_method(self):
        self.server.handle(body("record", {"a": 1}, id=7), context={"user": "ada"})
        (current,) = self.seen
        self.assertIsInstance(current, CallContext)
        self.assertEqual(current.call, Call("record", kwargs={"a": 1}, id=7))
        self.assertEqual(
            (current.method, current.args, dict(current.kwargs), current.id),
            ("record", (), {"a": 1}, 7),
        )
        self.assertEqual(dict(current.context), {"user": "ada"})

    def test_transport_context(self):
        self.assertEqual(
            self.result(body("whoami"), context={"user": "ada"})["result"], "ada"
        )

    def test_without_context(self):
        self.server.handle(body("record"))
        self.assertEqual(dict(self.seen[0].context), {})

    def test_each_call_in_a_batch(self):
        batch = json.dumps(
            [
                {"jsonrpc": "2.0", "method": "record", "params": [1], "id": 1},
                {"jsonrpc": "2.0", "method": "record", "params": [2]},
                {"jsonrpc": "2.0", "method": "record", "params": [3], "id": 3},
            ]
        )
        self.server.handle(batch, context={"user": "ada"})
        self.assertEqual([c.id for c in self.seen], [1, NO_ID, 3])
        self.assertEqual([c.args for c in self.seen], [(1,), (2,), (3,)])

    def test_notification(self):
        self.assertIsNone(self.server.handle(body("record", id=NO_ID)).body)
        self.assertIs(self.seen[0].id, NO_ID)

    def test_outside_a_call(self):
        with self.assertRaises(LookupError) as raised:
            current_call()
        self.assertIn("use_call", str(raised.exception))

    def test_reset_after_the_call(self):
        self.server.handle(body("record"))
        with self.assertRaises(LookupError):
            current_call()

    def test_reset_after_an_exception(self):
        self.dispatcher["fail"] = lambda: 1 / 0
        with self.assertLogs("jsonrpc.server"):
            self.server.handle(body("fail"))
        with self.assertRaises(LookupError):
            current_call()

    def test_context_is_read_only(self):
        context = {"user": "ada"}

        @self.dispatcher.add_method
        def tamper():
            current_call().context["user"] = "mallory"

        with self.assertLogs("jsonrpc.server"):
            error = self.result(body("tamper"), context=context)["error"]
        self.assertEqual(error["code"], -32000)  # TypeError: read-only mapping
        self.assertEqual(context, {"user": "ada"})

    def test_error_handler_sees_the_call(self):
        seen = []

        def handler(call, exc):
            seen.append((call, current_call().context["user"]))

        self.dispatcher["fail"] = lambda: 1 / 0
        server = Server(self.dispatcher, error_handler=handler)
        with self.assertLogs("jsonrpc.server"):
            server.handle(body("fail", id=5), context={"user": "ada"})
        self.assertEqual(seen, [(Call("fail", id=5), "ada")])

    def test_nested_server_calls(self):
        inner = Server(self.dispatcher)

        @self.dispatcher.add_method
        def outer():
            before = current_call().method
            inner.handle(body("record", id=2), context={"user": "inner"})
            return [before, current_call().method, current_call().context["user"]]

        result = self.result(body("outer"), context={"user": "outer"})["result"]
        self.assertEqual(result, ["outer", "outer", "outer"])
        self.assertEqual(self.seen[0].context["user"], "inner")

    def test_threads(self):
        # Several requests at once, each method waiting for the others to
        # have started, so the calls really overlap.
        barrier = threading.Barrier(4)

        @self.dispatcher.add_method
        def slow(n):
            barrier.wait(timeout=10)
            return [n, current_call().args[0], current_call().context["user"]]

        def run(n):
            return self.result(body("slow", [n], id=n), context={"user": n})["result"]

        with ThreadPoolExecutor(4) as pool:
            results = list(pool.map(run, range(4)))
        self.assertEqual(results, [[n, n, n] for n in range(4)])


class TestUseCall(unittest.TestCase):
    def test_calling_a_method_directly(self):
        def whoami():
            return current_call().context["user"]

        with use_call(Call("whoami"), context={"user": "ada"}) as current:
            self.assertEqual(whoami(), "ada")
            self.assertIs(current_call(), current)
        with self.assertRaises(LookupError):
            whoami()

    def test_nesting_restores_the_outer_call(self):
        with use_call(Call("outer")):
            with use_call(Call("inner")):
                self.assertEqual(current_call().method, "inner")
            self.assertEqual(current_call().method, "outer")

    def test_context_is_copied(self):
        context = {"user": "ada"}
        with use_call(Call("m"), context) as current:
            context["user"] = "changed"
            self.assertEqual(current.context["user"], "ada")
