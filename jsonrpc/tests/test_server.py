"""The 2.0 Server (#144, #147, #148, #173, #172)."""

import functools
import json
import logging
import unittest

from .. import errors
from ..dispatcher import Dispatcher
from ..models import Call
from ..serializers import JSONSerializer
from ..server import Response, Server


def strict_loads(body):
    """json.loads that rejects NaN/Infinity, like strict JSON parsers."""

    def reject(name):
        raise ValueError(name)

    return json.loads(body, parse_constant=reject)


def spec_dispatcher():
    """The methods used in section 7 of the JSON-RPC 2.0 specification."""
    d = Dispatcher()
    d["subtract"] = lambda minuend, subtrahend: minuend - subtrahend
    d["sum"] = lambda *numbers: sum(numbers)
    d["update"] = lambda *args: None
    d["foobar"] = lambda: None
    d["notify_hello"] = lambda *args: None
    d["notify_sum"] = lambda *args: None
    d["get_data"] = lambda: ["hello", 5]
    return d


class TestSpecificationExamples(unittest.TestCase):
    """Every example in section 7 of the specification, end to end."""

    def setUp(self):
        self.server = Server(spec_dispatcher())

    def assertResponds(self, request, expected):
        response = self.server.handle(request)
        self.assertFalse(response.close)
        if expected is None:
            self.assertIsNone(response.body)
        else:
            self.assertEqual(strict_loads(response.body), json.loads(expected))

    def test_positional_parameters(self):
        self.assertResponds(
            '{"jsonrpc": "2.0", "method": "subtract", "params": [42, 23], "id": 1}',
            '{"jsonrpc": "2.0", "result": 19, "id": 1}',
        )
        self.assertResponds(
            '{"jsonrpc": "2.0", "method": "subtract", "params": [23, 42], "id": 2}',
            '{"jsonrpc": "2.0", "result": -19, "id": 2}',
        )

    def test_named_parameters(self):
        self.assertResponds(
            '{"jsonrpc": "2.0", "method": "subtract", '
            '"params": {"subtrahend": 23, "minuend": 42}, "id": 3}',
            '{"jsonrpc": "2.0", "result": 19, "id": 3}',
        )
        self.assertResponds(
            '{"jsonrpc": "2.0", "method": "subtract", '
            '"params": {"minuend": 42, "subtrahend": 23}, "id": 4}',
            '{"jsonrpc": "2.0", "result": 19, "id": 4}',
        )

    def test_notification(self):
        self.assertResponds(
            '{"jsonrpc": "2.0", "method": "update", "params": [1,2,3,4,5]}', None
        )
        self.assertResponds('{"jsonrpc": "2.0", "method": "foobar"}', None)

    def test_non_existent_method(self):
        # The specification calls "foobar", which this dispatcher registers
        # for the notification example; any unregistered name behaves alike.
        self.assertResponds(
            '{"jsonrpc": "2.0", "method": "missing", "id": "1"}',
            '{"jsonrpc": "2.0", "error": {"code": -32601, '
            '"message": "Method not found"}, "id": "1"}',
        )

    def test_invalid_json(self):
        self.assertResponds(
            '{"jsonrpc": "2.0", "method": "foobar, "params": "bar", "baz]',
            '{"jsonrpc": "2.0", "error": {"code": -32700, '
            '"message": "Parse error"}, "id": null}',
        )

    def test_invalid_request_object(self):
        self.assertResponds(
            '{"jsonrpc": "2.0", "method": 1, "params": "bar"}',
            '{"jsonrpc": "2.0", "error": {"code": -32600, '
            '"message": "Invalid Request"}, "id": null}',
        )

    def test_batch_invalid_json(self):
        self.assertResponds(
            '[{"jsonrpc": "2.0", "method": "sum", "params": [1,2,4], "id": "1"},'
            '{"jsonrpc": "2.0", "method"]',
            '{"jsonrpc": "2.0", "error": {"code": -32700, '
            '"message": "Parse error"}, "id": null}',
        )

    def test_empty_array(self):
        self.assertResponds(
            "[]",
            '{"jsonrpc": "2.0", "error": {"code": -32600, '
            '"message": "Invalid Request"}, "id": null}',
        )

    def test_invalid_batch_but_not_empty(self):
        self.assertResponds(
            "[1]",
            '[{"jsonrpc": "2.0", "error": {"code": -32600, '
            '"message": "Invalid Request"}, "id": null}]',
        )

    def test_invalid_batch(self):
        error = (
            '{"jsonrpc": "2.0", "error": {"code": -32600, '
            '"message": "Invalid Request"}, "id": null}'
        )
        self.assertResponds("[1,2,3]", f"[{error},{error},{error}]")

    def test_batch(self):
        self.assertResponds(
            """[
            {"jsonrpc": "2.0", "method": "sum", "params": [1,2,4], "id": "1"},
            {"jsonrpc": "2.0", "method": "notify_hello", "params": [7]},
            {"jsonrpc": "2.0", "method": "subtract", "params": [42,23], "id": "2"},
            {"foo": "boo"},
            {"jsonrpc": "2.0", "method": "foo.get", "params": {"name": "myself"},
             "id": "5"},
            {"jsonrpc": "2.0", "method": "get_data", "id": "9"}
            ]""",
            """[
            {"jsonrpc": "2.0", "result": 7, "id": "1"},
            {"jsonrpc": "2.0", "result": 19, "id": "2"},
            {"jsonrpc": "2.0", "error": {"code": -32600,
             "message": "Invalid Request"}, "id": null},
            {"jsonrpc": "2.0", "error": {"code": -32601,
             "message": "Method not found"}, "id": "5"},
            {"jsonrpc": "2.0", "result": ["hello", 5], "id": "9"}
            ]""",
        )

    def test_batch_all_notifications(self):
        self.assertResponds(
            """[
            {"jsonrpc": "2.0", "method": "notify_sum", "params": [1,2,4]},
            {"jsonrpc": "2.0", "method": "notify_hello", "params": [7]}
            ]""",
            None,
        )


def request(method, params=None, id=1, **members):
    data = {"jsonrpc": "2.0", "method": method, "id": id, **members}
    if params is not None:
        data["params"] = params
    return json.dumps(data)


class ServerTestCase(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.dispatcher = Dispatcher()

        @self.dispatcher.add_method
        def add(a, b):
            self.calls.append(("add", a, b))
            return a + b

        self.server = Server(self.dispatcher)

    def reply(self, body, server=None):
        response = (server or self.server).handle(body)
        self.assertIsInstance(response, Response)
        return strict_loads(response.body)


class TestParams(ServerTestCase):
    def test_bound_before_the_call(self):
        # Wrong params: Invalid params, and the method doesn't run.
        for params in ([1], [1, 2, 3], {"a": 1}, {"a": 1, "b": 2, "c": 3}):
            error = self.reply(request("add", params))["error"]
            self.assertEqual(error["code"], -32602, params)
            self.assertNotIn("data", error)
        self.assertEqual(self.calls, [])

    def test_message_explains_the_mismatch(self):
        error = self.reply(request("add", [1]))["error"]
        self.assertIn("b", error["message"])

    def test_type_error_inside_the_method_is_a_server_error(self):
        self.dispatcher["len_of"] = lambda value: len(value)
        with self.assertLogs("jsonrpc.server", logging.ERROR):
            error = self.reply(request("len_of", [5]))["error"]
        self.assertEqual(error, {"code": -32000, "message": "Server error"})

    def test_callables(self):
        class Calculator:
            def double(self, x):
                return 2 * x

            def __call__(self, x):
                return x + 1

        self.dispatcher.add_object(Calculator())
        self.dispatcher["callable"] = Calculator()
        self.dispatcher["partial"] = functools.partial(lambda a, b: a - b, 10)
        self.dispatcher["star"] = lambda *args, **kwargs: [args, kwargs]
        self.dispatcher["builtin"] = len
        self.assertEqual(self.reply(request("calculator.double", [4]))["result"], 8)
        self.assertEqual(self.reply(request("callable", [4]))["result"], 5)
        self.assertEqual(self.reply(request("partial", [3]))["result"], 7)
        self.assertEqual(
            self.reply(request("star", {"k": 1}))["result"], [[], {"k": 1}]
        )
        self.assertEqual(self.reply(request("builtin", [[1, 2]]))["result"], 2)
        self.assertEqual(
            self.reply(request("partial", [3, 4]))["error"]["code"], -32602
        )

    def test_signature_cache_follows_replaced_methods(self):
        self.assertEqual(self.reply(request("add", [1, 2]))["result"], 3)
        self.dispatcher["add"] = lambda a: a  # same name, new signature
        self.assertEqual(self.reply(request("add", [1]))["result"], 1)

    def test_plain_dict_of_methods(self):
        server = Server({"echo": lambda x: x})
        self.assertEqual(self.reply(request("echo", ["hi"]), server)["result"], "hi")


class TestErrors(ServerTestCase):
    def test_unhandled_exception_hides_details(self):
        self.dispatcher["fail"] = lambda: {}["secret-key"]
        with self.assertLogs("jsonrpc.server", logging.ERROR) as logs:
            reply = self.reply(request("fail"))
        self.assertEqual(reply["error"], {"code": -32000, "message": "Server error"})
        self.assertNotIn("secret-key", json.dumps(reply))
        self.assertIn("secret-key", "\n".join(logs.output))  # traceback logged

    def test_raised_jsonrpc_error_is_sent(self):
        def withdraw(amount):
            raise errors.InvalidParamsError("must be positive", data={"amount": amount})

        self.dispatcher["withdraw"] = withdraw
        self.assertEqual(
            self.reply(request("withdraw", [-1]))["error"],
            {"code": -32602, "message": "must be positive", "data": {"amount": -1}},
        )

    def test_awaitable_result_needs_the_async_server(self):
        async def later():
            return 1

        self.dispatcher["later"] = later
        with self.assertLogs("jsonrpc.server", logging.ERROR):
            error = self.reply(request("later"))["error"]
        self.assertEqual(error["code"], -32603)


class TestErrorHandler(ServerTestCase):
    def setUp(self):
        super().setUp()
        self.seen = []
        self.dispatcher["denied"] = lambda: open("/nonexistent/x")  # noqa: SIM115
        self.dispatcher["app_error"] = lambda: (_ for _ in ()).throw(
            errors.InvalidParamsError("bad")
        )

    def server_with(self, handler):
        def recording(call, exc):
            self.seen.append((call.method, type(exc).__name__))
            return handler(call, exc)

        return Server(self.dispatcher, error_handler=recording)

    def test_maps_exceptions(self):
        class NotFoundError(errors.JSONRPCError):
            CODE = 404
            MESSAGE = "Not found"

        def handler(call, exc):
            if isinstance(exc, FileNotFoundError):
                return NotFoundError(data={"method": call.method})
            return None

        with self.assertLogs("jsonrpc.server", logging.ERROR):
            reply = self.reply(request("denied"), self.server_with(handler))
        self.assertEqual(
            reply["error"],
            {"code": 404, "message": "Not found", "data": {"method": "denied"}},
        )
        self.assertEqual(self.seen, [("denied", "FileNotFoundError")])

    def test_none_keeps_the_default(self):
        server = self.server_with(lambda call, exc: None)
        with self.assertLogs("jsonrpc.server", logging.ERROR):
            self.assertEqual(
                self.reply(request("denied"), server)["error"]["code"], -32000
            )
        self.assertEqual(
            self.reply(request("app_error"), server)["error"]["code"], -32602
        )
        self.assertEqual(
            self.seen,
            [("denied", "FileNotFoundError"), ("app_error", "InvalidParamsError")],
        )

    def test_called_for_notifications(self):
        server = self.server_with(lambda call, exc: None)
        with self.assertLogs("jsonrpc.server", logging.ERROR):
            response = server.handle('{"jsonrpc": "2.0", "method": "denied"}')
        self.assertIsNone(response.body)
        self.assertEqual(self.seen, [("denied", "FileNotFoundError")])

    def test_not_called_for_errors_the_server_raises(self):
        server = self.server_with(lambda call, exc: None)
        self.reply(request("missing"), server)
        self.reply(request("add", [1]), server)
        self.assertEqual(self.seen, [])

    def test_a_failing_handler_falls_back_to_the_default(self):
        def broken(call, exc):
            raise RuntimeError("handler bug")

        with self.assertLogs("jsonrpc.server", logging.ERROR) as logs:
            reply = self.reply(request("denied"), self.server_with(broken))
        self.assertEqual(reply["error"]["code"], -32000)
        self.assertIn("error_handler raised", "\n".join(logs.output))

    def test_a_wrong_return_value_is_ignored(self):
        with self.assertLogs("jsonrpc.server", logging.ERROR) as logs:
            reply = self.reply(
                request("denied"), self.server_with(lambda call, exc: "oops")
            )
        self.assertEqual(reply["error"]["code"], -32000)
        self.assertIn("not a JSONRPCError", "\n".join(logs.output))

    def test_receives_the_call(self):
        received = []

        def handler(call, exc):
            received.append(call)

        server = Server(self.dispatcher, error_handler=handler)
        with self.assertLogs("jsonrpc.server", logging.ERROR):
            server.handle(request("denied", id=7))
        self.assertEqual(received, [Call("denied", id=7)])


class TestVersions(ServerTestCase):
    V1 = '{"method": "add", "params": [1, 2], "id": 1}'

    def test_jsonrpc_10_is_opt_in(self):
        self.assertEqual(self.reply(self.V1)["error"]["code"], -32600)
        self.assertEqual(self.calls, [])

    def test_jsonrpc_10_enabled(self):
        server = Server(self.dispatcher, versions={"1.0", "2.0"})
        self.assertEqual(
            self.reply(self.V1, server), {"result": 3, "error": None, "id": 1}
        )
        self.assertEqual(self.reply(request("add", [1, 2]), server)["result"], 3)

    def test_jsonrpc_10_notification(self):
        server = Server(self.dispatcher, versions={"1.0", "2.0"})
        response = server.handle('{"method": "add", "params": [1, 2], "id": null}')
        self.assertEqual(response, Response(body=None))
        self.assertEqual(self.calls, [("add", 1, 2)])

    def test_jsonrpc_10_errors_use_the_10_format(self):
        server = Server(self.dispatcher, versions={"1.0"})
        reply = self.reply('{"method": "missing", "params": [], "id": 1}', server)
        self.assertEqual(
            reply,
            {
                "result": None,
                "error": {"code": -32601, "message": "Method not found"},
                "id": 1,
            },
        )

    def test_invalid_jsonrpc_10_request_closes_the_connection(self):
        server = Server(self.dispatcher, versions={"1.0", "2.0"})
        for body in (
            '{"method": "add", "params": {"a": 1}, "id": 1}',
            '{"method": "add", "id": 1}',
        ):
            self.assertEqual(server.handle(body), Response(body=None, close=True), body)
        only_v1 = Server(self.dispatcher, versions={"1.0"})
        for body in ("{", "[]", request("add", [1, 2])):
            self.assertEqual(
                only_v1.handle(body), Response(body=None, close=True), body
            )
        self.assertEqual(self.calls, [])

    def test_invalid_versions(self):
        for versions in ((), ("3.0",), {"2.0", "2"}):
            with self.assertRaises(ValueError):
                Server(self.dispatcher, versions=versions)


class TestJSONCompliance(ServerTestCase):
    def test_nan_in_request_is_a_parse_error(self):
        for literal in ("NaN", "Infinity", "-Infinity"):
            body = '{"jsonrpc": "2.0", "method": "add", "params": [1, %s], "id": 1}'
            reply = self.reply(body % literal)
            self.assertEqual(reply["error"]["code"], -32700, literal)
        self.assertEqual(self.calls, [])

    def test_nan_result_is_an_internal_error_and_logs_the_method(self):
        self.dispatcher["nan"] = lambda: float("nan")
        with self.assertLogs("jsonrpc.server", logging.ERROR) as logs:
            reply = self.reply(request("nan", id=3))
        self.assertEqual(
            reply,
            {
                "jsonrpc": "2.0",
                "error": {"code": -32603, "message": "Internal error"},
                "id": 3,
            },
        )
        self.assertIn("'nan'", "\n".join(logs.output))

    def test_one_bad_reply_in_a_batch(self):
        self.dispatcher["nan"] = lambda: float("nan")
        batch = json.dumps(
            [
                {"jsonrpc": "2.0", "method": "add", "params": [1, 2], "id": 1},
                {"jsonrpc": "2.0", "method": "nan", "id": 2},
            ]
        )
        with self.assertLogs("jsonrpc.server", logging.ERROR):
            replies = self.reply(batch)
        self.assertEqual(replies[0]["result"], 3)
        self.assertEqual(replies[1]["error"]["code"], -32603)

    def test_invalid_utf8_is_a_parse_error(self):
        self.assertEqual(self.reply(b"\xff\xfe")["error"]["code"], -32700)

    def test_custom_serializer_default(self):
        import datetime

        self.dispatcher["now"] = lambda: datetime.date(2026, 1, 2)
        server = Server(self.dispatcher, serializer=JSONSerializer(default=str))
        self.assertEqual(self.reply(request("now"), server)["result"], "2026-01-02")

    def test_broken_serializer_still_answers(self):
        class Broken(JSONSerializer):
            def dumps(self, obj):
                raise RuntimeError("serializer bug")

        server = Server(self.dispatcher, serializer=Broken())
        with self.assertLogs("jsonrpc.server", logging.ERROR):
            reply = self.reply(request("add", [1, 2]), server)
        self.assertEqual(reply["error"]["code"], -32603)

    def test_str_from_serializer_is_encoded(self):
        class Text(JSONSerializer):
            def dumps(self, obj):
                return json.dumps(obj)

        response = Server(self.dispatcher, serializer=Text()).handle(
            request("add", [1, 2])
        )
        self.assertIsInstance(response.body, bytes)


class TestBatchLimit(ServerTestCase):
    def batch(self, size):
        return json.dumps(
            [
                {"jsonrpc": "2.0", "method": "add", "params": [i, i], "id": i}
                for i in range(size)
            ]
        )

    def test_at_the_limit(self):
        server = Server(self.dispatcher, max_batch_size=3)
        replies = self.reply(self.batch(3), server)
        self.assertIsInstance(replies, list)  # not a single error object
        self.assertEqual([r["result"] for r in replies], [0, 2, 4])

    def test_over_the_limit_is_one_error_and_nothing_runs(self):
        server = Server(self.dispatcher, max_batch_size=3)
        reply = self.reply(self.batch(4), server)
        self.assertEqual(
            reply,
            {
                "jsonrpc": "2.0",
                "error": {
                    "code": -32600,
                    "message": "Invalid Request",
                    "data": {"max_batch_size": 3},
                },
                "id": None,
            },
        )
        self.assertEqual(self.calls, [])

    def test_default_and_no_limit(self):
        self.assertEqual(Server(self.dispatcher).max_batch_size, 100)
        self.assertEqual(self.reply(self.batch(101))["error"]["code"], -32600)
        server = Server(self.dispatcher, max_batch_size=None)
        self.assertEqual(len(self.reply(self.batch(101), server)), 101)

    def test_invalid_limit(self):
        with self.assertRaises(ValueError):
            Server(self.dispatcher, max_batch_size=0)


class TestSteps(ServerTestCase):
    def test_parse_dispatch_render(self):
        parsed = self.server.parse(request("add", [1, 2]))
        self.assertEqual(parsed, Call("add", (1, 2), id=1))
        reply = self.server.dispatch(parsed)
        self.assertEqual(reply.value, 3)
        self.assertEqual(
            strict_loads(self.server.render(reply)),
            {"jsonrpc": "2.0", "result": 3, "id": 1},
        )
        self.assertIsNone(self.server.render(None))

    def test_dispatch_batch(self):
        replies = self.server.dispatch(
            self.server.parse(
                json.dumps(
                    [
                        {"jsonrpc": "2.0", "method": "add", "params": [1, 2], "id": 1},
                        {"jsonrpc": "2.0", "method": "add", "params": [1, 2]},
                    ]
                )
            )
        )
        self.assertEqual([r.value for r in replies], [3])
