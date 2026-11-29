""" Test utility functionality."""
from ..utils import (
    JSONSerializable, DatetimeDecimalEncoder, is_invalid_params,
    render_method_map,
)

import datetime
import functools
import decimal
import json
import sys

if sys.version_info < (3, 3):
    from mock import patch
else:
    from unittest.mock import patch

if sys.version_info < (2, 7):
    import unittest2 as unittest
else:
    import unittest


class TestJSONSerializable(unittest.TestCase):

    """ Test JSONSerializable functionality."""

    def setUp(self):
        class A(JSONSerializable):
            @property
            def json(self):
                pass

        self._class = A

    def test_abstract_class(self):
        with self.assertRaises(TypeError):
            JSONSerializable()

        self._class()

    def test_definse_serialize_deserialize(self):
        """ Test classmethods of inherited class."""
        self.assertEqual(self._class.serialize({}), "{}")
        self.assertEqual(self._class.deserialize("{}"), {})

    def test_from_json(self):
        self.assertTrue(isinstance(self._class.from_json('{}'), self._class))

    def test_from_json_incorrect(self):
        with self.assertRaises(ValueError):
            self._class.from_json('[]')


class TestDatetimeDecimalEncoder(unittest.TestCase):

    """ Test DatetimeDecimalEncoder functionality."""

    def test_date_encoder(self):
        obj = datetime.date.today()

        with self.assertRaises(TypeError):
            json.dumps(obj)

        self.assertEqual(
            json.dumps(obj, cls=DatetimeDecimalEncoder),
            '"{0}"'.format(obj.isoformat()),
        )

    def test_datetime_encoder(self):
        obj = datetime.datetime.now()

        with self.assertRaises(TypeError):
            json.dumps(obj)

        self.assertEqual(
            json.dumps(obj, cls=DatetimeDecimalEncoder),
            '"{0}"'.format(obj.isoformat()),
        )

    def test_decimal_encoder(self):
        obj = decimal.Decimal('0.1')

        with self.assertRaises(TypeError):
            json.dumps(obj)

        result = json.dumps(obj, cls=DatetimeDecimalEncoder)
        self.assertTrue(isinstance(result, str))
        self.assertEqual(float(result), float(0.1))

    def test_default(self):
        encoder = DatetimeDecimalEncoder()
        with patch.object(json.JSONEncoder, 'default') as json_default:
            encoder.default("")

        self.assertEqual(json_default.call_count, 1)


class TestUtils(unittest.TestCase):

    """ Test utils functions."""

    def test_is_invalid_params_builtin(self):
        self.assertTrue(is_invalid_params(sum, 0, 0))
        # NOTE: builtin functions could not be recognized by inspect.isfunction
        # It would raise TypeError if parameters are incorrect already.
        # self.assertFalse(is_invalid_params(sum, [0, 0]))  # <- fails

    def test_is_invalid_params_args(self):
        self.assertTrue(is_invalid_params(lambda a, b: None, 0))
        self.assertTrue(is_invalid_params(lambda a, b: None, 0, 1, 2))

    def test_is_invalid_params_kwargs(self):
        self.assertTrue(is_invalid_params(lambda a: None, **{}))
        self.assertTrue(is_invalid_params(lambda a: None, **{"a": 0, "b": 1}))

    def test_invalid_params_correct(self):
        self.assertFalse(is_invalid_params(lambda: None))
        self.assertFalse(is_invalid_params(lambda a: None, 0))
        self.assertFalse(is_invalid_params(lambda a, b=0: None, 0))
        self.assertFalse(is_invalid_params(lambda a, b=0: None, 0, 0))

    def test_is_invalid_params_mixed(self):
        self.assertFalse(is_invalid_params(lambda a, b: None, 0, **{"b": 1}))
        self.assertFalse(is_invalid_params(
            lambda a, b, c=0: None, 0, **{"b": 1}))

    def test_is_invalid_params_py2(self):
        with patch('jsonrpc.utils.sys') as mock_sys:
            mock_sys.version_info = (2, 7)
            with patch('jsonrpc.utils.is_invalid_params_py2') as mock_func:
                is_invalid_params(lambda a: None, 0)

        assert mock_func.call_count == 1


class Service(object):
    def method(self, a, b=0):
        pass

    @classmethod
    def class_method(cls, a):
        pass


class TestIsInvalidParamsCallables(unittest.TestCase):

    """ is_invalid_params for callables other than plain functions (#47)."""

    def test_bound_method(self):
        method = Service().method
        self.assertFalse(is_invalid_params(method, 1))
        self.assertFalse(is_invalid_params(method, 1, 2))
        self.assertFalse(is_invalid_params(method, a=1))
        self.assertTrue(is_invalid_params(method))
        self.assertTrue(is_invalid_params(method, 1, 2, 3))
        self.assertTrue(is_invalid_params(method, c=1))

    def test_classmethod(self):
        self.assertFalse(is_invalid_params(Service.class_method, 1))
        self.assertTrue(is_invalid_params(Service.class_method, 1, 2))

    def test_star_args(self):
        func = lambda a, *args: None  # noqa: E731
        self.assertFalse(is_invalid_params(func, 1))
        self.assertFalse(is_invalid_params(func, 1, 2, 3))
        self.assertTrue(is_invalid_params(func))
        self.assertTrue(is_invalid_params(func, b=1))

    def test_star_kwargs(self):
        func = lambda a, **kwargs: None  # noqa: E731
        self.assertFalse(is_invalid_params(func, 1, b=2))
        self.assertFalse(is_invalid_params(func, a=1, b=2))
        self.assertTrue(is_invalid_params(func, 1, 2))

    def test_star_args_and_kwargs(self):
        func = lambda *args, **kwargs: None  # noqa: E731
        self.assertFalse(is_invalid_params(func))
        self.assertFalse(is_invalid_params(func, 1, 2, b=3))

    def test_callable_object_and_partial(self):
        class Callable(object):
            def __call__(self, a):
                pass

        self.assertFalse(is_invalid_params(Callable(), 1))
        self.assertTrue(is_invalid_params(Callable(), 1, 2))

        partial = functools.partial(lambda a, b: None, 1)
        self.assertFalse(is_invalid_params(partial, 2))
        self.assertTrue(is_invalid_params(partial, 2, 3))

    def test_builtin_is_invalid_params(self):
        # TypeError from C code is about the arguments it received.
        self.assertTrue(is_invalid_params(len, [1]))


class TestRenderMethodMap(unittest.TestCase):

    def test_escapes_names_and_docstrings(self):
        def method():
            """ <b>bold</b> & "quoted" """

        html = render_method_map({"<i>name</i>": method, "nodoc": lambda: 0})
        self.assertTrue(html.startswith("<h1>JSON-RPC map</h1><pre>"))
        self.assertNotIn("<b>", html)
        self.assertNotIn("<i>", html)
        self.assertIn("&lt;i&gt;name&lt;/i&gt;:", html)
        self.assertIn("&lt;b&gt;bold&lt;/b&gt; &amp; &quot;quoted&quot;", html)
        self.assertIn("nodoc: None", html)
