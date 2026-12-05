import functools
import json
import sys

from ..dispatcher import Dispatcher
from ..manager import JSONRPCResponseManager
from ..jsonrpc2 import (
    JSONRPC20BatchRequest,
    JSONRPC20BatchResponse,
    JSONRPC20Request,
    JSONRPC20Response,
)
from ..jsonrpc1 import JSONRPC10Request, JSONRPC10Response
from ..exceptions import JSONRPCDispatchException

if sys.version_info < (3, 3):
    from mock import MagicMock
else:
    from unittest.mock import MagicMock

if sys.version_info < (2, 7):
    import unittest2 as unittest
else:
    import unittest


class TestJSONRPCResponseManager(unittest.TestCase):
    def setUp(self):
        def raise_(e):
            raise e

        self.long_time_method = MagicMock()
        self.dispatcher = Dispatcher()
        self.dispatcher["add"] = sum
        self.dispatcher["multiply"] = lambda a, b: a * b
        self.dispatcher["list_len"] = len
        self.dispatcher["101_base"] = lambda **kwargs: int("101", **kwargs)
        self.dispatcher["error"] = lambda: raise_(
            KeyError("error_explanation"))
        self.dispatcher["type_error"] = lambda: raise_(
            TypeError("TypeError inside method"))
        self.dispatcher["long_time_method"] = self.long_time_method
        self.dispatcher["dispatch_error"] = lambda x: raise_(
            JSONRPCDispatchException(code=4000, message="error",
                                     data={"param": 1}))

        @self.dispatcher.add_method(context_arg="context")
        def return_json_rpc_id(context):
            return context["request"]._id

    def test_dispatch_error(self):
        request = JSONRPC20Request("dispatch_error", ["test"], _id=0)
        response = JSONRPCResponseManager.handle(request.json, self.dispatcher)
        self.assertTrue(isinstance(response, JSONRPC20Response))
        self.assertEqual(response.error["message"], "error")
        self.assertEqual(response.error["code"], 4000)
        self.assertEqual(response.error["data"], {"param": 1})

    def test_returned_type_response(self):
        request = JSONRPC20Request("add", [[]], _id=0)
        response = JSONRPCResponseManager.handle(request.json, self.dispatcher)
        self.assertTrue(isinstance(response, JSONRPC20Response))

    def test_returned_type_butch_response(self):
        request = JSONRPC20BatchRequest(
            JSONRPC20Request("add", [[]], _id=0))
        response = JSONRPCResponseManager.handle(request.json, self.dispatcher)
        self.assertTrue(isinstance(response, JSONRPC20BatchResponse))

    def test_returned_type_response_rpc10(self):
        request = JSONRPC10Request("add", [[]], _id=0)
        response = JSONRPCResponseManager.handle(request.json, self.dispatcher)
        self.assertTrue(isinstance(response, JSONRPC10Response))

    def test_rpc10_response_has_result_and_error(self):
        # JSON-RPC 1.0 responses carry both members, the unused one null (#113)
        req = '{"method": "add", "params": [[1, 2]], "id": 1}'
        response = JSONRPCResponseManager.handle(req, self.dispatcher)
        self.assertEqual(json.loads(response.json), {
            "result": 3, "error": None, "id": 1})

        req = '{"method": "does_not_exist", "params": [], "id": 2}'
        data = json.loads(
            JSONRPCResponseManager.handle(req, self.dispatcher).json)
        self.assertEqual(sorted(data), ["error", "id", "result"])
        self.assertIsNone(data["result"])
        self.assertEqual(data["error"]["code"], -32601)
        self.assertEqual(data["id"], 2)

    def test_batch_invalid_element_does_not_fail_batch(self):
        # #137: reproduction from the issue.
        req = '[{"jsonrpc": "2.0", "method": "add", "params": [[1, 2]], ' \
              '"id": 1}, 1]'
        response = JSONRPCResponseManager.handle(req, self.dispatcher)
        self.assertEqual(json.loads(response.json), [
            {"jsonrpc": "2.0", "result": 3, "id": 1},
            {"jsonrpc": "2.0", "error": {
                "code": -32600, "message": "Invalid Request"}, "id": None},
        ])

    def test_batch_invalid_elements_keep_their_position(self):
        req = json.dumps([
            {"jsonrpc": "2.0", "method": 1, "id": 1},           # invalid
            {"jsonrpc": "2.0", "method": "add", "params": [[1]], "id": 2},
            {"jsonrpc": "2.0", "method": "long_time_method"},   # notification
            {"foo": "bar"},                                     # invalid
            {"jsonrpc": "2.0", "method": "add", "params": [[2]], "id": 3},
        ])
        data = json.loads(
            JSONRPCResponseManager.handle(req, self.dispatcher).json)
        self.assertEqual([d.get("result", d.get("error", {}).get("code"))
                          for d in data], [-32600, 1, -32600, 2])
        self.assertEqual([d["id"] for d in data], [None, 2, None, 3])

    def test_batch_with_only_invalid_notifications_still_responds(self):
        # An invalid element can't be recognized as a notification.
        req = '[{"jsonrpc": "2.0", "method": 1}]'
        data = json.loads(
            JSONRPCResponseManager.handle(req, self.dispatcher).json)
        self.assertEqual(data[0]["error"]["code"], -32600)

    def test_from_data_batch_keeps_valid_requests(self):
        batch = JSONRPC20Request.from_data(
            [{"jsonrpc": "2.0", "method": "add", "id": 1}, 1])
        self.assertIsInstance(batch, JSONRPC20BatchRequest)
        self.assertEqual([r._id for r in batch.requests], [1])
        self.assertEqual([p for p, _ in batch.invalid_responses], [1])

    def test_from_data_single_invalid_still_raises(self):
        from ..exceptions import JSONRPCInvalidRequestException
        with self.assertRaises(JSONRPCInvalidRequestException):
            JSONRPC20Request.from_data({"jsonrpc": "2.0", "method": 1})
        with self.assertRaises(JSONRPCInvalidRequestException):
            JSONRPC20Request.from_data([])

    def test_rpc10_invalid_method_or_params_is_invalid_request(self):
        # Used to raise ValueError from handle() (HTTP 500 in the backends).
        for req in (
            '{"method": "add", "params": null, "id": 1}',
            '{"method": "add", "params": "x", "id": 1}',
            '{"method": "add", "params": {}, "id": 1}',
            '{"method": 1, "params": [], "id": 1}',
        ):
            response = JSONRPCResponseManager.handle(req, self.dispatcher)
            self.assertEqual(response.error["code"], -32600, req)
            self.assertIsNone(response._id, req)

    def test_rpc10_notification_null_id(self):
        # #176: used to raise "id could not be null for JSON-RPC1.0 Response".
        self.long_time_method.reset_mock()
        req = '{"method": "long_time_method", "params": [], "id": null}'
        self.assertIsNone(JSONRPCResponseManager.handle(req, self.dispatcher))
        self.long_time_method.assert_called_once_with()

    def test_rpc10_notification_errors_are_not_returned(self):
        for method in ("does_not_exist", "error", "type_error", "multiply"):
            req = '{"method": "%s", "params": [], "id": null}' % method
            self.assertIsNone(
                JSONRPCResponseManager.handle(req, self.dispatcher), method)

    def test_parse_request(self):
        request, error = JSONRPCResponseManager.parse_request(
            b'{"jsonrpc": "2.0", "method": "add", "id": 1}')
        self.assertIsNone(error)
        self.assertEqual(request.method, "add")

        request, error = JSONRPCResponseManager.parse_request('{')
        self.assertIsNone(request)
        self.assertEqual(error.error["code"], -32700)

        request, error = JSONRPCResponseManager.parse_request(
            '{"jsonrpc": "2.0", "method": 1}')
        self.assertIsNone(request)
        self.assertEqual(error.error["code"], -32600)

    def test_invalid_utf8_is_parse_error(self):
        response = JSONRPCResponseManager.handle(b'\xff\xfe', self.dispatcher)
        self.assertEqual(response.error["code"], -32700)

    def test_parse_error(self):
        req = '{"jsonrpc": "2.0", "method": "foobar, "params": "bar", "baz]'
        response = JSONRPCResponseManager.handle(req, self.dispatcher)
        self.assertTrue(isinstance(response, JSONRPC20Response))
        self.assertEqual(response.error["message"], "Parse error")
        self.assertEqual(response.error["code"], -32700)

    def test_invalid_request(self):
        req = '{"jsonrpc": "2.0", "method": 1, "params": "bar"}'
        response = JSONRPCResponseManager.handle(req, self.dispatcher)
        self.assertTrue(isinstance(response, JSONRPC20Response))
        self.assertEqual(response.error["message"], "Invalid Request")
        self.assertEqual(response.error["code"], -32600)

    def test_float_id_is_echoed(self):
        req = '{"jsonrpc": "2.0", "method": "add", "params": [[1, 2]], ' \
              '"id": 1.5}'
        response = JSONRPCResponseManager.handle(req, self.dispatcher)
        self.assertTrue(isinstance(response, JSONRPC20Response))
        self.assertEqual(response.result, 3)
        self.assertEqual(response._id, 1.5)

    def test_bool_id_is_invalid_request(self):
        req = '{"jsonrpc": "2.0", "method": "add", "params": [[1, 2]], ' \
              '"id": true}'
        response = JSONRPCResponseManager.handle(req, self.dispatcher)
        self.assertTrue(isinstance(response, JSONRPC20Response))
        self.assertEqual(response.error["code"], -32600)
        self.assertEqual(response._id, None)

    def test_non_finite_id_is_invalid_request(self):
        # The response must stay valid JSON: {"id": NaN} is not.
        for literal in ("NaN", "Infinity", "-Infinity"):
            req = '{"jsonrpc": "2.0", "method": "add", "params": [[1, 2]], ' \
                  '"id": %s}' % literal
            response = JSONRPCResponseManager.handle(req, self.dispatcher)
            self.assertEqual(response.error["code"], -32600)
            self.assertEqual(response._id, None)
            json.loads(response.json, parse_constant=self._reject_constant)

    @staticmethod
    def _reject_constant(name):
        raise ValueError("invalid JSON constant %s" % name)

    def test_method_not_found(self):
        request = JSONRPC20Request("does_not_exist", [[]], _id=0)
        response = JSONRPCResponseManager.handle(request.json, self.dispatcher)
        self.assertTrue(isinstance(response, JSONRPC20Response))
        self.assertEqual(response.error["message"], "Method not found")
        self.assertEqual(response.error["code"], -32601)

    def test_invalid_params(self):
        request = JSONRPC20Request("add", {"a": 0}, _id=0)
        response = JSONRPCResponseManager.handle(request.json, self.dispatcher)
        self.assertTrue(isinstance(response, JSONRPC20Response))
        self.assertEqual(response.error["message"], "Invalid params")
        self.assertEqual(response.error["code"], -32602)
        self.assertIn(response.error["data"]["message"], [
            'sum() takes no keyword arguments',
            "sum() got an unexpected keyword argument 'a'",
            'sum() takes at least 1 positional argument (0 given)',
        ])

    def test_invalid_params_custom_function(self):
        request = JSONRPC20Request("multiply", [0], _id=0)
        response = JSONRPCResponseManager.handle(request.json, self.dispatcher)
        self.assertTrue(isinstance(response, JSONRPC20Response))
        self.assertEqual(response.error["message"], "Invalid params")
        self.assertEqual(response.error["code"], -32602)

        request = JSONRPC20Request("multiply", [0, 1, 2], _id=0)
        response = JSONRPCResponseManager.handle(request.json, self.dispatcher)
        self.assertTrue(isinstance(response, JSONRPC20Response))
        self.assertEqual(response.error["message"], "Invalid params")
        self.assertEqual(response.error["code"], -32602)

        request = JSONRPC20Request("multiply", {"a": 1}, _id=0)
        response = JSONRPCResponseManager.handle(request.json, self.dispatcher)
        self.assertTrue(isinstance(response, JSONRPC20Response))
        self.assertEqual(response.error["message"], "Invalid params")
        self.assertEqual(response.error["code"], -32602)

        request = JSONRPC20Request("multiply", {"a": 1, "b": 2, "c": 3}, _id=0)
        response = JSONRPCResponseManager.handle(request.json, self.dispatcher)
        self.assertTrue(isinstance(response, JSONRPC20Response))
        self.assertEqual(response.error["message"], "Invalid params")
        self.assertEqual(response.error["code"], -32602)

    def test_server_error(self):
        request = JSONRPC20Request("error", _id=0)
        response = JSONRPCResponseManager.handle(request.json, self.dispatcher)
        self.assertTrue(isinstance(response, JSONRPC20Response))
        self.assertEqual(response.error["message"], "Server error")
        self.assertEqual(response.error["code"], -32000)
        self.assertEqual(response.error["data"]['type'], "KeyError")
        self.assertEqual(
            response.error["data"]['args'], ('error_explanation',))
        self.assertEqual(
            response.error["data"]['message'], "'error_explanation'")

    def test_notification_calls_method(self):
        request = JSONRPC20Request("long_time_method", is_notification=True)
        response = JSONRPCResponseManager.handle(request.json, self.dispatcher)
        self.assertEqual(response, None)
        self.long_time_method.assert_called_once_with()

    def test_notification_does_not_return_error_does_not_exist(self):
        request = JSONRPC20Request("does_not_exist", is_notification=True)
        response = JSONRPCResponseManager.handle(request.json, self.dispatcher)
        self.assertEqual(response, None)

    def test_notification_does_not_return_error_invalid_params(self):
        request = JSONRPC20Request("add", {"a": 0}, is_notification=True)
        response = JSONRPCResponseManager.handle(request.json, self.dispatcher)
        self.assertEqual(response, None)

    def test_notification_does_not_return_error(self):
        request = JSONRPC20Request("error", is_notification=True)
        response = JSONRPCResponseManager.handle(request.json, self.dispatcher)
        self.assertEqual(response, None)

    def test_type_error_inside_method(self):
        request = JSONRPC20Request("type_error", _id=0)
        response = JSONRPCResponseManager.handle(request.json, self.dispatcher)
        self.assertTrue(isinstance(response, JSONRPC20Response))
        self.assertEqual(response.error["message"], "Server error")
        self.assertEqual(response.error["code"], -32000)
        self.assertEqual(response.error["data"]['type'], "TypeError")
        self.assertEqual(
            response.error["data"]['args'], ('TypeError inside method',))
        self.assertEqual(
            response.error["data"]['message'], 'TypeError inside method')

    def test_invalid_params_before_dispatcher_error(self):
        request = JSONRPC20Request(
            "dispatch_error", ["invalid", "params"], _id=0)
        response = JSONRPCResponseManager.handle(request.json, self.dispatcher)
        self.assertTrue(isinstance(response, JSONRPC20Response))
        self.assertEqual(response.error["message"], "Invalid params")
        self.assertEqual(response.error["code"], -32602)

    def test_setting_json_rpc_id_in_context(self):
        request = JSONRPC20Request("return_json_rpc_id", _id=42)
        response = JSONRPCResponseManager.handle(request.json, self.dispatcher,
                                                 context={})
        self.assertEqual(response.data["result"], 42)

    def test_context_does_not_mutate_request_params(self):
        request = JSONRPC20Request("return_json_rpc_id", {}, _id=42)
        response = JSONRPCResponseManager.handle(request.json, self.dispatcher,
                                                 context={})
        self.assertEqual(response.data["result"], 42)
        self.assertEqual(response.request.params, {})

    def test_context_does_not_mutate_caller_dict(self):
        context = {"user": "alice"}
        request = JSONRPC20Request("return_json_rpc_id", _id=42)
        response = JSONRPCResponseManager.handle(request.json, self.dispatcher,
                                                 context=context)
        self.assertEqual(response.data["result"], 42)
        self.assertEqual(context, {"user": "alice"})

    def test_context_is_per_call_in_batch(self):
        seen = []

        @self.dispatcher.add_method(context_arg="context")
        def remember_request(context):
            seen.append(context)
            return context["user"]

        req = '''[
            {"jsonrpc": "2.0", "method": "remember_request", "id": 1,
             "params": {}},
            {"jsonrpc": "2.0", "method": "remember_request", "id": 2,
             "params": {}}
        ]'''
        response = JSONRPCResponseManager.handle(req, self.dispatcher,
                                                 context={"user": "alice"})
        self.assertEqual([r["result"] for r in response.data],
                         ["alice", "alice"])
        self.assertEqual([c["request"]._id for c in seen], [1, 2])
        for r in response.request.requests:
            self.assertEqual(r.params, {})

    def test_context_method_type_error_is_server_error(self):
        @self.dispatcher.add_method(context_arg="ctx")
        def boom(a, ctx):
            return len(a)  # TypeError raised inside the method

        req = '{"jsonrpc": "2.0", "method": "boom", "params": [1], "id": 1}'
        response = JSONRPCResponseManager.handle(req, self.dispatcher,
                                                 context={})
        self.assertEqual(response.error["code"], -32000)
        self.assertEqual(response.error["message"], "Server error")

    def test_context_keeps_dict_subclass_type_and_attributes(self):
        class Context(dict):
            pass

        context = Context(role="admin")
        context.user = "alice"
        seen = []

        @self.dispatcher.add_method(context_arg="context")
        def whoami(context):
            seen.append(context)
            return [context.user, context["role"]]

        request = JSONRPC20Request("whoami", _id=1)
        response = JSONRPCResponseManager.handle(request.json, self.dispatcher,
                                                 context=context)
        self.assertEqual(response.data["result"], ["alice", "admin"])
        self.assertIsInstance(seen[0], Context)
        self.assertIsNot(seen[0], context)
        self.assertEqual(context, {"role": "admin"})


class TestTypeErrorClassification(unittest.TestCase):

    """ TypeError inside a method is a server error, not Invalid params (#47).

    A call whose params do not fit the method's signature is Invalid params
    (-32602). A TypeError raised inside the method is a server error (-32000),
    whatever kind of callable the method is.

    """

    def setUp(self):
        def bug(*args, **kwargs):
            return len(5)  # TypeError raised inside the method

        def pass_through(f):
            @functools.wraps(f)
            def wrapper(*args, **kwargs):
                return f(*args, **kwargs)
            return wrapper

        class Service(object):
            def bug(self, a):
                return len(a)

            def add(self, a, b):
                return a + b

        class Callable(object):
            def __call__(self, a):
                return len(a)

        self.dispatcher = Dispatcher()
        self.dispatcher.add_object(Service())
        self.dispatcher["star_args"] = bug
        self.dispatcher["callable"] = Callable()
        self.dispatcher["partial"] = functools.partial(
            lambda prefix, a: len(a), "prefix")
        self.dispatcher["decorated"] = pass_through(lambda a, b: len(a))

        @self.dispatcher.add_method(context_arg="ctx")
        def with_context(a, ctx):
            return len(a)

    def call(self, method, params, context=None):
        request = JSONRPC20Request(method, params, _id=1)
        response = JSONRPCResponseManager.handle(
            request.json, self.dispatcher, context)
        return response.error["code"]

    def test_type_error_inside_bound_method(self):
        self.assertEqual(self.call("service.bug", [1]), -32000)
        self.assertEqual(self.call("service.bug", {"a": 1}), -32000)

    def test_invalid_params_bound_method(self):
        self.assertEqual(self.call("service.add", [1]), -32602)
        self.assertEqual(self.call("service.add", [1, 2, 3]), -32602)
        self.assertEqual(self.call("service.add", {"a": 1, "c": 2}), -32602)

    def test_type_error_inside_star_args_function(self):
        self.assertEqual(self.call("star_args", []), -32000)
        self.assertEqual(self.call("star_args", [1, 2]), -32000)
        self.assertEqual(self.call("star_args", {"x": 1}), -32000)

    def test_callable_object(self):
        self.assertEqual(self.call("callable", [1]), -32000)
        self.assertEqual(self.call("callable", [1, 2]), -32602)

    def test_partial(self):
        self.assertEqual(self.call("partial", [1]), -32000)
        self.assertEqual(self.call("partial", [1, 2]), -32602)

    @unittest.skipIf(sys.version_info < (3, 3),
                     "Python 2 functools.wraps does not set __wrapped__")
    def test_decorated_function_uses_wrapped_signature(self):
        self.assertEqual(self.call("decorated", [1, 2]), -32000)
        self.assertEqual(self.call("decorated", [1]), -32602)

    def test_context_arg_with_positional_params(self):
        self.assertEqual(self.call("with_context", [1], context={}), -32000)
        self.assertEqual(
            self.call("with_context", [1, 2], context={}), -32602)

    def test_server_error_data_is_inner_type_error(self):
        request = JSONRPC20Request("service.bug", [1], _id=1)
        response = JSONRPCResponseManager.handle(
            request.json, self.dispatcher)
        self.assertEqual(response.error["message"], "Server error")
        self.assertEqual(response.error["data"]["type"], "TypeError")
        try:
            len(1)
        except TypeError as e:
            inner_message = str(e)  # interpreter-specific wording
        self.assertEqual(response.error["data"]["message"], inner_message)
