"""Unserializable data still produces a valid JSON-RPC response (#139, #46).

The manager returns response objects and serialization happens later, when
the caller reads ``.json``. These tests check that ``.json`` never raises and
always returns a valid JSON-RPC response for the request's id.
"""

import datetime
import json
import unittest
from unittest.mock import patch

from ..dispatcher import Dispatcher
from ..exceptions import JSONRPCDispatchException
from ..manager import JSONRPCResponseManager
from ..utils import DatetimeDecimalEncoder


class Unserializable:
    def __repr__(self):
        return "<Unserializable>"


def raise_(e):
    raise e


INTERNAL_ERROR = {"code": -32603, "message": "Internal error"}


class TestUnserializableResponses(unittest.TestCase):
    def setUp(self):
        self.dispatcher = Dispatcher()
        self.dispatcher["now"] = lambda: datetime.datetime(2020, 1, 1)
        self.dispatcher["object"] = lambda: Unserializable()
        self.dispatcher["ok"] = lambda: "ok"
        self.dispatcher["raise_object"] = lambda: raise_(
            ValueError("bad value", Unserializable())
        )

    def handle(self, request):
        response = JSONRPCResponseManager.handle(json.dumps(request), self.dispatcher)
        return json.loads(response.json)

    def test_unserializable_result_is_internal_error(self):
        # Reproduction from #139.
        data = self.handle({"jsonrpc": "2.0", "method": "now", "id": 1})
        self.assertEqual(
            data,
            {
                "jsonrpc": "2.0",
                "error": INTERNAL_ERROR,
                "id": 1,
            },
        )

    def test_unserializable_exception_args_are_repr(self):
        # Reproduction from #46: the server error keeps its type and message.
        data = self.handle({"jsonrpc": "2.0", "method": "raise_object", "id": 1})
        self.assertEqual(data["id"], 1)
        self.assertEqual(data["error"]["code"], -32000)
        self.assertEqual(data["error"]["message"], "Server error")
        self.assertEqual(data["error"]["data"]["type"], "ValueError")
        self.assertEqual(
            data["error"]["data"]["args"], ["'bad value'", "<Unserializable>"]
        )

    def test_unserializable_error_data_is_internal_error(self):
        from ..exceptions import JSONRPCDispatchException

        self.dispatcher["dispatch"] = lambda: raise_(
            JSONRPCDispatchException(4000, "app error", Unserializable())
        )
        data = self.handle({"jsonrpc": "2.0", "method": "dispatch", "id": 1})
        self.assertEqual(data["error"], INTERNAL_ERROR)

    def test_jsonrpc10(self):
        data = self.handle({"method": "object", "params": [], "id": 1})
        self.assertEqual(
            data,
            {
                "result": None,
                "error": INTERNAL_ERROR,
                "id": 1,
            },
        )

    def test_batch_keeps_serializable_responses(self):
        data = self.handle(
            [
                {"jsonrpc": "2.0", "method": "ok", "id": 1},
                {"jsonrpc": "2.0", "method": "object", "id": 2},
                {"jsonrpc": "2.0", "method": "raise_object", "id": 3},
            ]
        )
        self.assertEqual(data[0], {"jsonrpc": "2.0", "result": "ok", "id": 1})
        self.assertEqual(data[1]["error"], INTERNAL_ERROR)
        self.assertEqual(data[1]["id"], 2)
        self.assertEqual(data[2]["error"]["code"], -32000)
        self.assertEqual(data[2]["id"], 3)

    def test_batch_uses_custom_serializer(self):
        # Backends set response.serialize; batches used to ignore it.
        response = JSONRPCResponseManager.handle(
            json.dumps(
                [
                    {"jsonrpc": "2.0", "method": "now", "id": 1},
                    {"jsonrpc": "2.0", "method": "ok", "id": 2},
                ]
            ),
            self.dispatcher,
        )
        response.serialize = lambda s: json.dumps(s, cls=DatetimeDecimalEncoder)
        data = json.loads(response.json)
        self.assertEqual(data[0]["result"], "2020-01-01T00:00:00")
        self.assertEqual(data[1]["result"], "ok")

    def test_serialization_error_is_logged(self):
        with patch("jsonrpc.base.logger") as logger:
            self.handle({"jsonrpc": "2.0", "method": "now", "id": 1})
        self.assertEqual(logger.exception.call_count, 1)

    def test_serializable_response_unchanged(self):
        data = self.handle({"jsonrpc": "2.0", "method": "ok", "id": 1})
        self.assertEqual(data, {"jsonrpc": "2.0", "result": "ok", "id": 1})


def strict_json(text):
    """json.loads that rejects NaN and Infinity, like strict JSON parsers."""

    def reject(name):
        raise ValueError(f"invalid JSON constant {name}")

    return json.loads(text, parse_constant=reject)


class TestNonFiniteNumbers(unittest.TestCase):
    """NaN and Infinity are not valid JSON (#198)."""

    def setUp(self):
        self.dispatcher = Dispatcher()
        self.dispatcher["nan"] = lambda: float("nan")
        self.dispatcher["inf"] = lambda: {"x": [1, float("inf")]}
        self.dispatcher["neg_inf"] = lambda: float("-inf")
        self.dispatcher["ok"] = lambda: 1.5
        self.dispatcher["error_data"] = lambda: raise_(
            JSONRPCDispatchException(4000, "error", {"x": float("nan")})
        )

    def handle(self, request):
        response = JSONRPCResponseManager.handle(json.dumps(request), self.dispatcher)
        return strict_json(response.json)

    def test_result_is_internal_error(self):
        for method in ("nan", "inf", "neg_inf"):
            data = self.handle({"jsonrpc": "2.0", "method": method, "id": 1})
            self.assertEqual(data["error"], INTERNAL_ERROR, method)
            self.assertEqual(data["id"], 1)

    def test_finite_float_unchanged(self):
        data = self.handle({"jsonrpc": "2.0", "method": "ok", "id": 1})
        self.assertEqual(data["result"], 1.5)

    def test_error_data(self):
        data = self.handle({"jsonrpc": "2.0", "method": "error_data", "id": 1})
        self.assertEqual(data["error"], INTERNAL_ERROR)

    def test_batch_keeps_other_responses(self):
        data = self.handle(
            [
                {"jsonrpc": "2.0", "method": "ok", "id": 1},
                {"jsonrpc": "2.0", "method": "nan", "id": 2},
            ]
        )
        self.assertEqual(data[0]["result"], 1.5)
        self.assertEqual(data[1]["error"], INTERNAL_ERROR)

    def test_jsonrpc10(self):
        data = self.handle({"method": "nan", "params": [], "id": 1})
        self.assertEqual(data, {"result": None, "error": INTERNAL_ERROR, "id": 1})
