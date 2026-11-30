"""Utility functions for package."""

import datetime
import decimal
import html
import inspect
import json
from abc import ABC, abstractmethod


def html_escape(s):
    """Escape &, <, > and quotes for use in HTML."""
    return html.escape(s, quote=True)


class JSONSerializable(ABC):
    """Common functionality for json serializable objects."""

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
    """Encoder for datetime and decimal serialization.

    Usage: json.dumps(object, cls=DatetimeDecimalEncoder)
    NOTE: _iterencode does not work

    """

    def default(self, o):
        """Encode JSON.

        :return str: A JSON encoded string

        """
        if isinstance(o, decimal.Decimal):
            return float(o)

        if isinstance(o, (datetime.datetime, datetime.date)):
            return o.isoformat()

        return json.JSONEncoder.default(self, o)


def render_method_map(dispatcher):
    """HTML page listing the dispatcher's methods and their docstrings.

    Used by the Django and Flask ``/map`` views. Method names and docstrings
    are HTML-escaped.

    .. versionadded: 1.15.2

    """
    return "<h1>JSON-RPC map</h1><pre>{0}</pre>".format(
        "\n\n".join(
            [
                "{0}: {1}".format(
                    html_escape(name),
                    html_escape("None" if method.__doc__ is None else method.__doc__),
                )
                for name, method in dispatcher.items()
            ]
        )
    )


def is_invalid_params(func, *args, **kwargs):
    """Check, whether TypeError from func(*args, **kwargs) is due to params.

    Called after func(*args, **kwargs) raised TypeError. Returns True if the
    parameters do not match the signature of func (the client sent invalid
    params), False if they do (the TypeError was raised inside func).

    Binds the parameters to the signature of func the same way a call
    does, so bound methods, callable objects, ``functools.partial`` and
    functions with ``*args`` / ``**kwargs`` are handled correctly. Builtins
    (implemented in C) are treated as invalid params: their TypeErrors are
    about the arguments they received.

    .. versionchanged: 1.15.1
      Use ``inspect.Signature.bind`` instead of counting parameters.

    .. versionchanged: 2.0
      Python 2 path (``is_invalid_params_py2``) and ``is_invalid_params_py3``
      removed.

    """
    if inspect.isbuiltin(func):
        return True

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
