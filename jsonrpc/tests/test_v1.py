"""JSON-RPC 1.0 wire format (jsonrpc.v1, #172).

TestSpecificationExamples covers both examples in section 4 of
https://www.jsonrpc.org/specification_v1.
"""

import json
import unittest

from .. import v1
from ..errors import InvalidRequestError, MethodNotFoundError, ServerError
from ..models import NO_ID, Call, Failure, Result


def parse(text):
    return v1.parse(json.loads(text))


class TestSpecificationExamples(unittest.TestCase):
    def test_echo(self):
        call = parse('{ "method": "echo", "params": ["Hello JSON-RPC"], "id": 1}')
        self.assertEqual(call, Call("echo", ("Hello JSON-RPC",), id=1, version="1.0"))
        self.assertEqual(
            v1.render(Result(1, "Hello JSON-RPC", "1.0")),
            json.loads('{ "result": "Hello JSON-RPC", "error": null, "id": 1}'),
        )

    def test_chat(self):
        # Client requests and their responses.
        for text, request_id in (
            (
                '{"method": "postMessage", "params": ["Hello all!"], "id": 99}',
                99,
            ),
            (
                '{"method": "postMessage", "params": ["I have a question:"], '
                '"id": 101}',
                101,
            ),
        ):
            call = parse(text)
            self.assertEqual((call.method, call.id), ("postMessage", request_id))
            self.assertFalse(call.is_notification)
            self.assertEqual(
                v1.render(Result(request_id, 1, "1.0")),
                {"result": 1, "error": None, "id": request_id},
            )

        # Notifications (sent by the service in the example): "id" is null.
        for text in (
            '{"method": "handleMessage", "params": ["user1", "we were just talking"], '
            '"id": null}',
            '{"method": "handleMessage", "params": ["user3", "sorry, gotta go now, '
            'ttyl"], "id": null}',
            '{"method": "userLeft", "params": ["user3"], "id": null}',
        ):
            call = parse(text)
            self.assertTrue(call.is_notification, text)
            self.assertIs(call.id, NO_ID)
            self.assertEqual(call.version, "1.0")


class TestParse(unittest.TestCase):
    def assertInvalid(self, data):
        failure = v1.parse(data)
        self.assertIsInstance(failure, Failure, data)
        self.assertIsInstance(failure.error, InvalidRequestError)
        self.assertEqual((failure.id, failure.version), (None, "1.0"))

    def test_ids_of_any_type(self):
        # "id - The request id. This can be of any type."
        for value in ("a", 0, 7, -1.5, True, False, [1, "x"], {"session": 1}, ""):
            self.assertEqual(
                v1.parse({"method": "m", "params": [], "id": value}).id, value
            )

    def test_invalid_ids(self):
        for value in (float("nan"), float("inf"), [float("nan")], {"a": float("inf")}):
            self.assertInvalid({"method": "m", "params": [], "id": value})

    def test_all_three_members_are_required(self):
        self.assertInvalid({"method": "m", "params": []})
        self.assertInvalid({"method": "m", "id": 1})
        self.assertInvalid({"params": [], "id": 1})

    def test_no_other_members(self):
        self.assertInvalid({"method": "m", "params": [], "id": 1, "extra": 1})
        # a 2.0 marker is not a 1.0 request
        self.assertInvalid({"jsonrpc": "2.0", "method": "m", "params": [], "id": 1})

    def test_method_must_be_a_string(self):
        for value in (1, None, ["m"]):
            self.assertInvalid({"method": value, "params": [], "id": 1})

    def test_params_must_be_an_array(self):
        # "params - An Array of objects": no named params, no null.
        for value in (None, {}, {"a": 1}, "x", 1):
            self.assertInvalid({"method": "m", "params": value, "id": 1})
        call = v1.parse({"method": "m", "params": [], "id": 1})
        self.assertEqual((call.args, dict(call.kwargs)), ((), {}))

    def test_no_batches(self):
        self.assertInvalid([{"method": "m", "params": [], "id": 1}])
        self.assertInvalid([])

    def test_not_an_object(self):
        for data in (1, "s", None, True):
            self.assertInvalid(data)


class TestRender(unittest.TestCase):
    def test_result_has_null_error(self):
        self.assertEqual(
            v1.render(Result("a", None, "1.0")),
            {"result": None, "error": None, "id": "a"},
        )

    def test_error_has_null_result(self):
        self.assertEqual(
            v1.render(Failure(1, MethodNotFoundError(), "1.0")),
            {
                "result": None,
                "error": {"code": -32601, "message": "Method not found"},
                "id": 1,
            },
        )

    def test_error_data_and_object_id(self):
        rendered = v1.render(Failure({"s": 1}, ServerError(data={"x": 1}), "1.0"))
        self.assertEqual(rendered["error"]["data"], {"x": 1})
        self.assertEqual(rendered["id"], {"s": 1})
