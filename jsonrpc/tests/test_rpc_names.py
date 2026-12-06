"""Method names starting with "rpc." (#119).

The JSON-RPC 2.0 specification reserves them "for rpc-internal methods and
extensions", such as OpenRPC's rpc.discover: they may be registered
explicitly, and unregistered ones are simply not found.
"""

import json
import unittest
import warnings

from ..dispatcher import Dispatcher
from ..manager import JSONRPCResponseManager
from ..server import Server

DISCOVER = {"openrpc": "1.2.6", "info": {"title": "API", "version": "1"}}


def request(method):
    return json.dumps({"jsonrpc": "2.0", "method": method, "id": 1})


class TestServing(unittest.TestCase):
    def setUp(self):
        self.dispatcher = Dispatcher()
        self.dispatcher.add_method(lambda: DISCOVER, name="rpc.discover")

    def test_server(self):
        server = Server(self.dispatcher)
        reply = json.loads(server.handle(request("rpc.discover")).body)
        self.assertEqual(reply["result"], DISCOVER)
        reply = json.loads(server.handle(request("rpc.missing")).body)
        self.assertEqual(reply["error"]["code"], -32601)

    def test_1x_api(self):
        # The reproduction from #119: the 1.x request model rejected every
        # rpc.* name, so rpc.discover was unreachable (-32600).
        response = JSONRPCResponseManager.handle(
            request("rpc.discover"), self.dispatcher
        )
        self.assertEqual(response.result, DISCOVER)
        response = JSONRPCResponseManager.handle(
            request("rpc.missing"), self.dispatcher
        )
        self.assertEqual(response.error["code"], -32601)


class Rpc:
    def ping(self):
        return "pong"


class RPC:
    def ping(self):
        return "pong"


class RpcClient:
    def ping(self):
        return "pong"


class TestRegistration(unittest.TestCase):
    def assertWarnsReserved(self, register):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            register(Dispatcher())
        self.assertEqual([w.category for w in caught], [UserWarning])
        self.assertIn("reserves", str(caught[0].message))
        self.assertEqual(caught[0].filename, __file__)  # points at the caller

    def assertSilent(self, register):
        d = Dispatcher()
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            register(d)
        return d

    def test_class_name_prefix_warns(self):
        self.assertWarnsReserved(lambda d: d.add_class(Rpc))
        self.assertWarnsReserved(lambda d: d.add_object(RPC()))

    def test_still_registered(self):
        # A warning, not an error: code that registered such classes in 1.x
        # still starts.
        d = Dispatcher()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            d.add_class(Rpc)
        self.assertIn("rpc.ping", d)

    def test_explicit_names_are_silent(self):
        d = self.assertSilent(lambda d: d.add_method(lambda: 1, name="rpc.discover"))
        self.assertIn("rpc.discover", d)
        d = self.assertSilent(lambda d: d.__setitem__("rpc.x", lambda: 1))
        self.assertIn("rpc.x", d)
        d = self.assertSilent(
            lambda d: d.add_dict({"discover": lambda: 1}, prefix="rpc")
        )
        self.assertIn("rpc.discover", d)

    def test_other_class_names_are_silent(self):
        d = self.assertSilent(lambda d: d.add_object(RpcClient()))
        self.assertIn("rpcclient.ping", d)
