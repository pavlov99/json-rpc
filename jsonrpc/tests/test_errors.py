"""One exception hierarchy for JSON-RPC errors (#146, #40)."""

import copy
import json
import pickle
import unittest
import warnings

from .. import exceptions
from ..dispatcher import Dispatcher
from ..errors import (
    InternalError,
    InvalidParamsError,
    InvalidRequestError,
    JSONRPCError,
    MethodNotFoundError,
    ParseError,
    ServerError,
)
from ..exceptions import JSONRPCDispatchException
from ..manager import JSONRPCResponseManager

PREDEFINED = [
    (ParseError, -32700, "Parse error"),
    (InvalidRequestError, -32600, "Invalid Request"),
    (MethodNotFoundError, -32601, "Method not found"),
    (InvalidParamsError, -32602, "Invalid params"),
    (InternalError, -32603, "Internal error"),
    (ServerError, -32000, "Server error"),
]


class InsufficientFundsError(JSONRPCError):
    CODE = 1001
    MESSAGE = "Insufficient funds"


class TestHierarchy(unittest.TestCase):
    def test_errors_are_exceptions(self):
        for cls, code, message in PREDEFINED:
            error = cls()
            self.assertIsInstance(error, Exception)
            self.assertIsInstance(error, JSONRPCError)
            self.assertEqual((error.code, error.message), (code, message))
            self.assertEqual(str(error), message)
            with self.assertRaises(cls):
                raise error

    def test_1x_names_are_the_same_classes(self):
        self.assertIs(exceptions.JSONRPCError, JSONRPCError)
        self.assertIs(exceptions.JSONRPCParseError, ParseError)
        self.assertIs(exceptions.JSONRPCInvalidRequest, InvalidRequestError)
        self.assertIs(exceptions.JSONRPCMethodNotFound, MethodNotFoundError)
        self.assertIs(exceptions.JSONRPCInvalidParams, InvalidParamsError)
        self.assertIs(exceptions.JSONRPCInternalError, InternalError)
        self.assertIs(exceptions.JSONRPCServerError, ServerError)

    def test_jsonrpc_exception_is_jsonrpc_error(self):
        # 1.x had a second base class; it is now the same one.
        self.assertIs(exceptions.JSONRPCException, JSONRPCError)

    def test_invalid_request_exception_is_invalid_request_error(self):
        e = exceptions.JSONRPCInvalidRequestException("Missed fields: method")
        self.assertIsInstance(e, InvalidRequestError)
        self.assertEqual((e.code, e.message), (-32600, "Missed fields: method"))
        self.assertEqual(exceptions.JSONRPCInvalidRequestException().code, -32600)

    def test_all_names_end_with_error(self):
        from .. import errors

        for name in errors.__all__:
            self.assertTrue(name.endswith("Error"), name)

    def test_top_level_imports(self):
        import jsonrpc

        self.assertIs(jsonrpc.InvalidParamsError, InvalidParamsError)
        self.assertIs(jsonrpc.JSONRPCError, JSONRPCError)


class TestConstructor(unittest.TestCase):
    def test_message_first(self):
        error = InvalidParamsError("amount must be positive", data={"amount": -1})
        self.assertEqual(error.code, -32602)
        self.assertEqual(error.message, "amount must be positive")
        self.assertEqual(error.data, {"amount": -1})
        self.assertEqual(str(error), "amount must be positive")

    def test_base_with_keyword_code(self):
        error = JSONRPCError("Empty request", code=-32001)
        self.assertEqual((error.code, error.message), (-32001, "Empty request"))

    def test_base_requires_code_and_message(self):
        with self.assertRaises(ValueError):
            JSONRPCError("no code")
        with self.assertRaises(ValueError):
            JSONRPCError(code=1)

    def test_predefined_code_is_fixed(self):
        self.assertEqual(InvalidParamsError(code=1).code, -32602)

    def test_application_error_class(self):
        error = InsufficientFundsError(data={"balance": 3})
        self.assertEqual(error.code, 1001)
        self.assertEqual(error.message, "Insufficient funds")
        self.assertEqual(error._data["data"], {"balance": 3})

    def test_1x_positional_order_is_deprecated(self):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            error = JSONRPCError(4000, "Custom", {"x": 1})
        self.assertEqual(
            (error.code, error.message, error.data), (4000, "Custom", {"x": 1})
        )
        self.assertEqual([w.category for w in caught], [DeprecationWarning])
        self.assertIn(__file__, [w.filename for w in caught])  # caller's line

    def test_keywords_are_not_reordered(self):
        # message=1 is an invalid message, not the 1.x order.
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            with self.assertRaises(ValueError):
                JSONRPCError(code=1, message=1)

    def test_bad_arguments(self):
        with self.assertRaises(TypeError):
            JSONRPCError("m", code=1, unknown=2)
        with self.assertRaises(TypeError):
            JSONRPCError("m", message="again", code=1)
        with self.assertRaises(TypeError):
            JSONRPCError("m", None, 1, "extra")

    def test_data_none_means_no_data_member(self):
        error = InvalidParamsError(data={"a": 1})
        error.data = None
        self.assertNotIn("data", error._data)


class TestPicklingAndCopy(unittest.TestCase):
    def test_roundtrip(self):
        errors = [
            InvalidParamsError("bad", data={"a": 1}),
            InsufficientFundsError(),
            JSONRPCError("custom", code=7),
            JSONRPCDispatchException(4000, "dispatch", [1, 2]),
        ]
        for error in errors:
            for clone in (pickle.loads(pickle.dumps(error)), copy.copy(error)):
                self.assertIs(type(clone), type(error))
                self.assertEqual(clone._data, error._data)
                self.assertEqual(str(clone), str(error))


class TestDispatchException(unittest.TestCase):
    def test_is_an_error(self):
        e = JSONRPCDispatchException(code=4000, message="error", data={"p": 1})
        self.assertIsInstance(e, JSONRPCError)
        self.assertIsInstance(e, exceptions.JSONRPCException)
        self.assertIs(e.error, e)
        self.assertEqual(
            e.error._data, {"code": 4000, "message": "error", "data": {"p": 1}}
        )

    def test_positional_1x_signature(self):
        with warnings.catch_warnings():
            warnings.simplefilter("error")  # its own signature: no warning
            e = JSONRPCDispatchException(4000, "error")
        self.assertEqual((e.code, e.message), (4000, "error"))


class TestRaisingFromMethods(unittest.TestCase):
    def setUp(self):
        self.dispatcher = Dispatcher()

        @self.dispatcher.add_method
        def withdraw(amount):
            if amount <= 0:
                raise InvalidParamsError(
                    "amount must be positive", data={"amount": amount}
                )
            raise InsufficientFundsError(data={"balance": 0})

        @self.dispatcher.add_method
        def custom():
            raise JSONRPCError("Empty request", code=-32001)

    def call(self, method, params=None):
        request = {"jsonrpc": "2.0", "method": method, "id": 1}
        if params is not None:
            request["params"] = params
        response = JSONRPCResponseManager.handle(json.dumps(request), self.dispatcher)
        return json.loads(response.json)

    def test_predefined_error_with_details(self):
        self.assertEqual(
            self.call("withdraw", [-5])["error"],
            {
                "code": -32602,
                "message": "amount must be positive",
                "data": {"amount": -5},
            },
        )

    def test_application_error(self):
        self.assertEqual(
            self.call("withdraw", [5])["error"],
            {"code": 1001, "message": "Insufficient funds", "data": {"balance": 0}},
        )

    def test_base_error_with_code(self):
        self.assertEqual(
            self.call("custom")["error"],
            {"code": -32001, "message": "Empty request"},
        )
