""" Utility functions for package."""
from abc import ABCMeta, abstractmethod
import datetime
import decimal
import functools
import inspect
import json
import sys

from . import six

try:
    from html import escape as _escape  # Python 3
except ImportError:
    from cgi import escape as _escape  # Python 2


def html_escape(s):
    """ Escape &, <, > and quotes for use in HTML."""
    return _escape(s, quote=True)


def json_dumps(obj, **kwargs):
    """ json.dumps for responses: NaN and Infinity raise ValueError.

    Python's json.dumps writes them as NaN / Infinity by default, which is
    not valid JSON (#198). Raising lets the response's serialization
    fallback send an Internal error instead.

    """
    kwargs.setdefault("allow_nan", False)
    return json.dumps(obj, **kwargs)


class JSONSerializable(six.with_metaclass(ABCMeta, object)):

    """ Common functionality for json serializable objects."""

    serialize = staticmethod(json.dumps)
    deserialize = staticmethod(json.loads)

    @abstractmethod
    def json(self):
        raise NotImplementedError()

    @classmethod
    def from_json(cls, json_str):
        data = cls.deserialize(json_str)

        if not isinstance(data, dict):
            raise ValueError("data should be dict")

        return cls(**data)


class DatetimeDecimalEncoder(json.JSONEncoder):

    """ Encoder for datetime and decimal serialization.

    Usage: json.dumps(object, cls=DatetimeDecimalEncoder)
    NOTE: _iterencode does not work

    """

    def default(self, o):
        """ Encode JSON.

        :return str: A JSON encoded string

        """
        if isinstance(o, decimal.Decimal):
            return float(o)

        if isinstance(o, (datetime.datetime, datetime.date)):
            return o.isoformat()

        return json.JSONEncoder.default(self, o)


def render_method_map(dispatcher):
    """ HTML page listing the dispatcher's methods and their docstrings.

    Used by the Django and Flask ``/map`` views. Method names and docstrings
    are HTML-escaped.

    .. versionadded: 1.15.2

    """
    return "<h1>JSON-RPC map</h1><pre>{0}</pre>".format("\n\n".join([
        "{0}: {1}".format(html_escape(name), html_escape(
            "None" if method.__doc__ is None else method.__doc__))
        for name, method in dispatcher.items()
    ]))


def is_invalid_params_py2(func, *args, **kwargs):
    """ Check, whether function 'func' accepts parameters 'args', 'kwargs'.

    NOTE: Method is called after funct(*args, **kwargs) generated TypeError,
    it is aimed to destinguish TypeError because of invalid parameters from
    TypeError from inside the function.

    .. versionadded: 1.9.0

    .. versionchanged: 1.15.1
      Support bound methods, callable objects, ``functools.partial`` and
      functions with ``*args`` / ``**kwargs``. Decorated functions are
      checked against the wrapper's signature: Python 2 ``functools.wraps``
      does not record the wrapped function.

    """
    if isinstance(func, functools.partial):
        keywords = dict(func.keywords or {})
        keywords.update(kwargs)
        return is_invalid_params_py2(
            func.func, *(func.args + args), **keywords)

    if not inspect.isfunction(func) and not inspect.ismethod(func) and \
            not inspect.isclass(func) and hasattr(func, "__call__"):
        # Callable object: inspect its __call__ method.
        func = func.__call__

    if inspect.ismethod(func) and func.__self__ is not None:
        # Bound method: getargspec includes the bound first argument (self).
        args = (func.__self__,) + args
        func = func.__func__

    try:
        funcargs, varargs, varkwargs, defaults = inspect.getargspec(func)
    except TypeError:
        # Not a Python function (e.g. a class): cannot inspect.
        return True

    unexpected = set(kwargs.keys()) - set(funcargs)
    if unexpected and varkwargs is None:
        return True

    params = [funcarg for funcarg in funcargs if funcarg not in kwargs]
    funcargs_required = funcargs[:-len(defaults)] \
        if defaults is not None \
        else funcargs
    params_required = [
        funcarg for funcarg in funcargs_required
        if funcarg not in kwargs
    ]

    too_many = varargs is None and len(args) > len(params)
    return len(args) < len(params_required) or too_many


def is_invalid_params_py3(func, *args, **kwargs):
    """ Check, whether function 'func' accepts parameters 'args', 'kwargs'.

    Binds the parameters to the signature of 'func' the same way a call does,
    so bound methods, callable objects, ``functools.partial`` and functions
    with ``*args`` / ``**kwargs`` are handled correctly.

    .. versionadded: 1.11.2

    .. versionchanged: 1.15.1
      Use ``inspect.Signature.bind`` instead of counting parameters.

    """
    try:
        signature = inspect.signature(func)
    except (TypeError, ValueError):
        # No signature available (some builtins): cannot inspect.
        return True

    try:
        signature.bind(*args, **kwargs)
    except TypeError:
        return True

    return False


def is_invalid_params(func, *args, **kwargs):
    """ Check, whether TypeError from func(*args, **kwargs) is due to params.

    Called after func(*args, **kwargs) raised TypeError. Returns True if the
    parameters do not match the signature of func (the client sent invalid
    params), False if they do (the TypeError was raised inside func).

    Builtins (implemented in C) are treated as invalid params: their
    TypeErrors are about the arguments they received.

    """
    if inspect.isbuiltin(func):
        return True

    if sys.version_info >= (3, 3):
        return is_invalid_params_py3(func, *args, **kwargs)
    else:
        return is_invalid_params_py2(func, *args, **kwargs)
