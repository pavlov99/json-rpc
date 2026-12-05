from django.views.decorators.csrf import csrf_exempt

try:
    from django.conf.urls import url  # Django <4.0
except ImportError:
    from django.urls import re_path as url  # Django >=4.0

import logging

from django.conf import settings
from django.http import HttpResponse, HttpResponseNotAllowed

from ..dispatcher import Dispatcher
from ..manager import JSONRPCResponseManager, Response
from ..utils import DatetimeDecimalEncoder, json_dumps, render_method_map

logger = logging.getLogger(__name__)


def response_serialize(obj):
    """Serializes response's data object to JSON."""
    return json_dumps(obj, cls=DatetimeDecimalEncoder)


class JSONRPCAPI:
    def __init__(self, dispatcher=None):
        self.dispatcher = dispatcher if dispatcher is not None else Dispatcher()

    @property
    def urls(self):
        urls = [
            url(r"^$", self.jsonrpc, name="endpoint"),
        ]

        if getattr(settings, "JSONRPC_MAP_VIEW_ENABLED", settings.DEBUG):
            urls.append(url(r"^map$", self.jsonrpc_map, name="map"))

        return urls

    @csrf_exempt
    def jsonrpc(self, request):
        """JSON-RPC 2.0 handler."""

        def inject_request(jsonrpc_request):
            if jsonrpc_request.params is None:
                # Not "params or {}": an empty list must stay a list, since
                # JSON-RPC 1.0 params can't be an object.
                jsonrpc_request.params = {}
            if isinstance(jsonrpc_request.params, dict):
                jsonrpc_request.params.update(request=request)
            if isinstance(jsonrpc_request.params, list):
                jsonrpc_request.params.insert(0, request)

        if request.method != "POST":
            return HttpResponseNotAllowed(["POST"])

        jsonrpc_request, error = JSONRPCResponseManager.parse_request(request.body)
        response: Response | None = error
        if jsonrpc_request is not None:
            requests = getattr(jsonrpc_request, "requests", [jsonrpc_request])
            for jsonrpc_req in requests:
                inject_request(jsonrpc_req)

            response = JSONRPCResponseManager.handle_request(
                jsonrpc_request, self.dispatcher
            )

        body = ""  # notifications only: no body
        if response:
            # Per-instance serializer; replaced by the 2.0 adapters (#171).
            response.serialize = response_serialize  # type: ignore[assignment]
            body = response.json

        return HttpResponse(body, content_type="application/json")

    def jsonrpc_map(self, request):
        """Map of json-rpc available calls.

        :return str:

        """
        return HttpResponse(render_method_map(self.dispatcher))


api = JSONRPCAPI()
