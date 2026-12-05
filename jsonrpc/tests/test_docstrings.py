"""Examples in docstrings are run as doctests, so they stay correct."""

import doctest
import importlib
import unittest

# jsonrpc.dispatcher is also the name of the module-level Dispatcher instance
# in jsonrpc/__init__.py, so modules are imported by name.
MODULES = ["jsonrpc.dispatcher"]


class TestDocstringExamples(unittest.TestCase):
    def test_examples(self):
        for name in MODULES:
            module = importlib.import_module(name)
            result = doctest.testmod(module)
            self.assertGreater(result.attempted, 0, name)
            self.assertEqual(result.failed, 0, name)
