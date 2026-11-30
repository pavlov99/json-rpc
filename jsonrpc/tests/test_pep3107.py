import unittest

from ..manager import JSONRPCResponseManager


def distance(a: float, b: float) -> float:
    return (a ** 2 + b ** 2) ** 0.5


class TestJSONRPCResponseManager(unittest.TestCase):
    def test_typeerror_with_annotations(self):
        """A method with annotations called with wrong arguments gets
        Invalid params instead of an exception from the signature check.
        """
        dispatcher = {
            "distance": distance,
        }

        req = '{"jsonrpc": "2.0", "method": "distance", "params": [], "id": 1}'
        result = JSONRPCResponseManager.handle(req, dispatcher)

        # Make sure this returns JSONRPCInvalidParams rather than raising
        # UnboundLocalError
        self.assertEqual(result.error['code'], -32602)
