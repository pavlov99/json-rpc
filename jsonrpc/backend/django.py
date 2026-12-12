from __future__ import absolute_import

from django.views.decorators.csrf import csrf_exempt

try:
    from django.conf.urls import url  # Django <4.0
except ImportError:
    from django.urls import re_path as url  # Django >=4.0

from django.conf import settings
from django.http import HttpResponse, HttpResponseNotAllowed
import logging

from ..manager import JSONRPCResponseManager
from ..utils import DatetimeDecimalEncoder, json_dumps, render_method_map
from ..dispatcher import Dispatcher


logger = logging.getLogger(__name__)


def response_serialize(obj):
    """ Serializes response's data object to JSON. """
    return json_dumps(obj, cls=DatetimeDecimalEncoder)


class JSONRPCAPI(object):
    def __init__(self, dispatcher=None):
        self.dispatcher = dispatcher if dispatcher is not None \
            else Dispatcher()

    @property
    def urls(self):
        urls = [
            url(r'^$', self.jsonrpc, name='endpoint'),
        ]

        if getattr(settings, 'JSONRPC_MAP_VIEW_ENABLED', settings.DEBUG):
            urls.append(
                url(r'^map$', self.jsonrpc_map, name='map')
            )

        return urls

    @csrf_exempt
    def jsonrpc(self, request, *args, **kwargs):
        """ JSON-RPC 2.0 handler.

        Arguments captured from the URL, such as those of
        ``path('<slug:tenant>/', include(api.urls))``, are accepted and not
        passed to the methods, which can read them from
        ``request.resolver_match``.

        """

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

        jsonrpc_request, response = JSONRPCResponseManager.parse_request(
            request.body)
        if jsonrpc_request is not None:
            requests = getattr(jsonrpc_request, 'requests', [jsonrpc_request])
            for jsonrpc_req in requests:
                inject_request(jsonrpc_req)

            response = JSONRPCResponseManager.handle_request(
                jsonrpc_request, self.dispatcher)

        if response:
            response.serialize = response_serialize
            response = response.json
        else:
            response = ""  # notifications only: no body (was "None")

        return HttpResponse(response, content_type="application/json")

    def jsonrpc_map(self, request, *args, **kwargs):
        """ Map of json-rpc available calls.

        :return str:

        """
        return HttpResponse(render_method_map(self.dispatcher))


api = JSONRPCAPI()
