import logging

from .errors import InternalError
from .utils import JSONSerializable, json_dumps

logger = logging.getLogger(__name__)


def serializes(serialize, data):
    """Return True if serialize(data) succeeds."""
    try:
        serialize(data)
    except Exception:
        return False
    return True


class JSONRPCBaseRequest(JSONSerializable):
    """Base class for JSON-RPC 1.0 and JSON-RPC 2.0 requests."""

    def __init__(self, method=None, params=None, _id=None, is_notification=None):
        self.data = dict()
        self.method = method
        self.params = params
        self._id = _id
        self.is_notification = is_notification

    @property
    def data(self):
        return self._data

    @data.setter
    def data(self, value):
        if not isinstance(value, dict):
            raise ValueError("data should be dict")

        self._data = value

    @property
    def args(self):
        """Method position arguments.

        :return tuple args: method position arguments.

        """
        return tuple(self.params) if isinstance(self.params, list) else ()

    @property
    def kwargs(self):
        """Method named arguments.

        :return dict kwargs: method named arguments.

        """
        return self.params if isinstance(self.params, dict) else {}

    @property
    def json(self):
        return self.serialize(self.data)


class JSONRPCBaseResponse(JSONSerializable):
    """Base class for JSON-RPC 1.0 and JSON-RPC 2.0 responses."""

    # Responses must be valid JSON: no NaN or Infinity (#198).
    serialize = staticmethod(json_dumps)

    def __init__(self, **kwargs):
        self.data = dict()

        # Not try/except KeyError: that would also hide a KeyError raised
        # inside the setters.
        if "result" in kwargs:
            self.result = kwargs["result"]

        if "error" in kwargs:
            self.error = kwargs["error"]

        self._id = kwargs.get("_id")

        if "result" not in kwargs and "error" not in kwargs:
            raise ValueError("Either result or error should be used")

        self.request: JSONRPCBaseRequest | None = None

    @property
    def data(self):
        return self._data

    @data.setter
    def data(self, value):
        if not isinstance(value, dict):
            raise ValueError("data should be dict")

        self._data = value

    @property
    def json(self):
        """Serialized response; always a valid JSON-RPC response.

        If the response cannot be serialized (e.g. a method returned an
        object the serializer does not support), a fallback response for the
        same id is serialized instead, see fallback_data.

        .. versionchanged: 1.15.1
          Never raises on unserializable data.

        """
        try:
            return self.serialize(self.data)
        except Exception:
            logger.exception(
                "Could not serialize JSON-RPC response (id=%r), "
                "sending a fallback response",
                self._id,
            )

        return self.serialize(self.fallback_data(self.serialize))

    def fallback_data(self, serialize):
        """Data to send instead of self.data when it cannot be serialized.

        For an error built from an exception (data with "args"), the args are
        replaced by their repr(), keeping the error code, type and message.
        Otherwise the response is replaced by an Internal error (-32603)
        without data.

        .. versionadded: 1.15.1

        """
        data = self.data
        error = data.get("error")
        error_data = error.get("data") if isinstance(error, dict) else None
        if isinstance(error_data, dict) and "args" in error_data:
            args = error_data["args"]
            if isinstance(args, (list, tuple)):
                args = [repr(arg) for arg in args]
            else:
                args = repr(args)
            safe = dict(data, error=dict(error, data=dict(error_data, args=args)))
            if serializes(serialize, safe):
                return safe

        return type(self)(error=InternalError()._data, _id=self._id).data
