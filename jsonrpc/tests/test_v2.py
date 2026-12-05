"""JSON-RPC 2.0 wire format (jsonrpc.v2) and the models it produces (#145).

TestSpecificationExamples covers every example in section 7 of
https://www.jsonrpc.org/specification: requests are parsed with v2.parse,
and the replies the server would produce are rendered with v2.render and
compared with the specification's responses. Dispatch (calling the methods)
comes with the Server in step 4 of docs/design/v2.md.
"""

import dataclasses
import json
import pickle
import unittest

from .. import v2
from ..errors import (
    InvalidParamsError,
    InvalidRequestError,
    MethodNotFoundError,
    ParseError,
)
from ..models import NO_ID, Call, Failure, NoId, Result

INVALID_REQUEST = {"code": -32600, "message": "Invalid Request"}


def parse(text):
    return v2.parse(json.loads(text))


def rendered(replies):
    if isinstance(replies, list):
        return [v2.render(r) for r in replies]
    return v2.render(replies)


class TestSpecificationExamples(unittest.TestCase):
    def test_positional_parameters(self):
        call = parse(
            '{"jsonrpc": "2.0", "method": "subtract", "params": [42, 23], "id": 1}'
        )
        self.assertEqual(call, Call("subtract", (42, 23), id=1))
        self.assertEqual(
            rendered(Result(1, 19)), {"jsonrpc": "2.0", "result": 19, "id": 1}
        )

    def test_named_parameters(self):
        call = parse(
            '{"jsonrpc": "2.0", "method": "subtract", '
            '"params": {"subtrahend": 23, "minuend": 42}, "id": 3}'
        )
        self.assertEqual(call.args, ())
        self.assertEqual(dict(call.kwargs), {"subtrahend": 23, "minuend": 42})
        self.assertEqual(call.id, 3)

    def test_notification(self):
        call = parse('{"jsonrpc": "2.0", "method": "update", "params": [1,2,3,4,5]}')
        self.assertTrue(call.is_notification)
        self.assertEqual(call.args, (1, 2, 3, 4, 5))

        call = parse('{"jsonrpc": "2.0", "method": "foobar"}')
        self.assertTrue(call.is_notification)
        self.assertEqual((call.args, dict(call.kwargs)), ((), {}))

    def test_non_existent_method(self):
        call = parse('{"jsonrpc": "2.0", "method": "foobar", "id": "1"}')
        self.assertEqual(call, Call("foobar", id="1"))
        self.assertEqual(
            rendered(Failure(call.id, MethodNotFoundError())),
            {
                "jsonrpc": "2.0",
                "error": {"code": -32601, "message": "Method not found"},
                "id": "1",
            },
        )

    def test_invalid_json(self):
        # Deserializing is the server's job; this is the reply it renders.
        self.assertEqual(
            rendered(Failure(None, ParseError())),
            {
                "jsonrpc": "2.0",
                "error": {"code": -32700, "message": "Parse error"},
                "id": None,
            },
        )

    def test_invalid_request_object(self):
        failure = parse('{"jsonrpc": "2.0", "method": 1, "params": "bar"}')
        self.assertEqual(
            rendered(failure), {"jsonrpc": "2.0", "error": INVALID_REQUEST, "id": None}
        )

    def test_empty_array(self):
        failure = parse("[]")
        self.assertIsInstance(failure, Failure)  # a single error, not an array
        self.assertEqual(
            rendered(failure), {"jsonrpc": "2.0", "error": INVALID_REQUEST, "id": None}
        )

    def test_invalid_batch_but_not_empty(self):
        self.assertEqual(
            rendered(parse("[1]")),
            [{"jsonrpc": "2.0", "error": INVALID_REQUEST, "id": None}],
        )

    def test_invalid_batch(self):
        self.assertEqual(
            rendered(parse("[1,2,3]")),
            [{"jsonrpc": "2.0", "error": INVALID_REQUEST, "id": None}] * 3,
        )

    def test_batch(self):
        items = parse(
            """[
            {"jsonrpc": "2.0", "method": "sum", "params": [1,2,4], "id": "1"},
            {"jsonrpc": "2.0", "method": "notify_hello", "params": [7]},
            {"jsonrpc": "2.0", "method": "subtract", "params": [42,23], "id": "2"},
            {"foo": "boo"},
            {"jsonrpc": "2.0", "method": "foo.get", "params": {"name": "myself"},
             "id": "5"},
            {"jsonrpc": "2.0", "method": "get_data", "id": "9"}
        ]"""
        )
        self.assertEqual(
            [type(item).__name__ for item in items],
            ["Call", "Call", "Call", "Failure", "Call", "Call"],
        )
        self.assertTrue(items[1].is_notification)

        # The replies a server would produce, notifications left out.
        replies = [
            Result("1", 7),
            Result("2", 19),
            items[3],
            Failure("5", MethodNotFoundError()),
            Result("9", ["hello", 5]),
        ]
        self.assertEqual(
            rendered(replies),
            json.loads(
                """[
            {"jsonrpc": "2.0", "result": 7, "id": "1"},
            {"jsonrpc": "2.0", "result": 19, "id": "2"},
            {"jsonrpc": "2.0", "error": {"code": -32600,
             "message": "Invalid Request"}, "id": null},
            {"jsonrpc": "2.0", "error": {"code": -32601,
             "message": "Method not found"}, "id": "5"},
            {"jsonrpc": "2.0", "result": ["hello", 5], "id": "9"}
        ]"""
            ),
        )

    def test_batch_all_notifications(self):
        items = parse(
            """[
            {"jsonrpc": "2.0", "method": "notify_sum", "params": [1,2,4]},
            {"jsonrpc": "2.0", "method": "notify_hello", "params": [7]}
        ]"""
        )
        self.assertTrue(all(item.is_notification for item in items))


def request(**members):
    return {"jsonrpc": "2.0", "method": "m", **members}


class TestParseRequest(unittest.TestCase):
    def assertInvalid(self, data):
        failure = v2.parse_request(data)
        self.assertIsInstance(failure, Failure, data)
        self.assertIsInstance(failure.error, InvalidRequestError)
        self.assertIsNone(failure.id)

    def test_ids(self):
        for value in ("abc", "", 0, 7, -3, 1.5, None):
            self.assertEqual(v2.parse_request(request(id=value)).id, value)
        self.assertIs(v2.parse_request(request()).id, NO_ID)

    def test_invalid_ids(self):
        for value in (True, False, float("nan"), float("inf"), [], {}):
            self.assertInvalid(request(id=value))

    def test_null_id_is_not_a_notification(self):
        self.assertFalse(v2.parse_request(request(id=None)).is_notification)

    def test_jsonrpc_member(self):
        # MUST be exactly "2.0" (1.x accepted any value, e.g. "2")
        for value in ("1.0", "2", "2.0 ", 2.0, 2, None, ""):
            self.assertInvalid(request(jsonrpc=value))
        self.assertInvalid({"method": "m", "id": 1})

    def test_method_member(self):
        for value in (1, None, ["m"], {"m": 1}):
            self.assertInvalid(request(method=value))
        self.assertInvalid({"jsonrpc": "2.0", "id": 1})

    def test_rpc_names_are_parsed(self):
        # Reserving rpc.* is server policy (#119), not a parse error.
        self.assertEqual(
            v2.parse_request(request(method="rpc.discover")).method, "rpc.discover"
        )

    def test_unknown_member(self):
        self.assertInvalid(request(id=1, extra=True))

    def test_params(self):
        call = v2.parse_request(request(params=[1, [2]]))
        self.assertEqual((call.args, dict(call.kwargs)), ((1, [2]), {}))
        call = v2.parse_request(request(params={"a": 1}))
        self.assertEqual((call.args, dict(call.kwargs)), ((), {"a": 1}))
        call = v2.parse_request(request())  # member omitted: no params
        self.assertEqual((call.args, dict(call.kwargs)), ((), {}))

    def test_invalid_params(self):
        # If present, params MUST be a structured value: null is invalid
        # (1.x accepted it as "no params").
        for value in (None, "bar", 1, 1.5, True):
            self.assertInvalid(request(params=value))

    def test_kwargs_are_read_only_copies(self):
        params = {"a": 1}
        call = v2.parse_request(request(params=params))
        params["a"] = 2  # the request data changes later...
        self.assertEqual(call.kwargs["a"], 1)  # ...the call doesn't
        with self.assertRaises(TypeError):
            call.kwargs["a"] = 3

    def test_not_an_object(self):
        for data in (1, "s", None, True, 1.5):
            self.assertInvalid(data)
            self.assertIsInstance(v2.parse(data), Failure)  # not a batch


class TestRender(unittest.TestCase):
    def test_null_result(self):
        self.assertEqual(
            v2.render(Result(1, None)), {"jsonrpc": "2.0", "result": None, "id": 1}
        )

    def test_error_with_data(self):
        error = InvalidParamsError("amount must be positive", data={"amount": -1})
        self.assertEqual(
            v2.render(Failure("a", error))["error"],
            {
                "code": -32602,
                "message": "amount must be positive",
                "data": {"amount": -1},
            },
        )

    def test_render_does_not_share_the_error_dict(self):
        error = InvalidParamsError()
        v2.render(Failure(1, error))["error"]["message"] = "changed"
        self.assertEqual(error.message, "Invalid params")


class TestModels(unittest.TestCase):
    def test_no_id_singleton(self):
        self.assertIs(NoId(), NO_ID)
        self.assertEqual(repr(NO_ID), "NO_ID")
        self.assertIs(pickle.loads(pickle.dumps(NO_ID)), NO_ID)

    def test_immutable(self):
        call = Call("m", (1,), id=1)
        for obj, name in (
            (call, "method"),
            (Result(1, 2), "value"),
            (Failure(1, InvalidParamsError()), "id"),
        ):
            with self.assertRaises(dataclasses.FrozenInstanceError):
                setattr(obj, name, None)
            with self.assertRaises((AttributeError, TypeError)):
                obj.extra = 1  # slots: no other attributes

    def test_defaults(self):
        call = Call("m")
        self.assertEqual((call.args, dict(call.kwargs), call.version), ((), {}, "2.0"))
        self.assertTrue(call.is_notification)
