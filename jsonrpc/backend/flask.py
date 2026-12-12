from __future__ import absolute_import

import logging
from uuid import uuid4

from flask import Blueprint, request, Response

from ..manager import JSONRPCResponseManager
from ..utils import DatetimeDecimalEncoder, json_dumps, render_method_map
from ..dispatcher import Dispatcher


logger = logging.getLogger(__name__)

# Media types accepted when check_content_type is True.
JSON_CONTENT_TYPES = (
    "application/json",
    "application/json-rpc",
    "application/jsonrequest",
)


class JSONRPCAPI(object):
    def __init__(self, dispatcher=None, check_content_type=True):
        """

        :param dispatcher: methods dispatcher
        :param check_content_type: if True (default), the request
            Content-Type must be application/json (application/json-rpc and
            application/jsonrequest are accepted too, with any charset);
            other requests get HTTP 415. This also stops browsers from
            sending cross-site requests without a CORS preflight. If False,
            any Content-Type is accepted, and a form-encoded body is read as
            the JSON request.
        :return:

        .. versionchanged: 1.15.2
          check_content_type is enforced; it used to be ignored.

        """
        self.dispatcher = dispatcher if dispatcher is not None \
            else Dispatcher()
        self.check_content_type = check_content_type

    def as_blueprint(self, name=None):
        blueprint = Blueprint(name if name else str(uuid4()), __name__)
        blueprint.add_url_rule(
            '/', view_func=self.jsonrpc, methods=['POST'])
        blueprint.add_url_rule(
            '/map', view_func=self.jsonrpc_map, methods=['GET'])
        return blueprint

    def as_view(self):
        return self.jsonrpc

    def jsonrpc(self, **kwargs):
        """ JSON-RPC handler.

        Variables of the URL rule, such as those of a blueprint registered
        with ``subdomain='<tenant>'`` or ``url_prefix='/<version>'``, are
        accepted and not passed to the methods, which can read them from
        ``flask.request.view_args``.

        """
        if self.check_content_type and \
                request.mimetype not in JSON_CONTENT_TYPES:
            return Response(
                "Unsupported Media Type: Content-Type must be "
                "application/json\n",
                status=415, content_type="text/plain")

        jsonrpc_request, response = JSONRPCResponseManager.parse_request(
            self._get_request_str())
        if jsonrpc_request is not None:
            response = JSONRPCResponseManager.handle_request(
                jsonrpc_request, self.dispatcher)

        if response:
            response.serialize = self._serialize
            response = response.json

        return Response(response, content_type="application/json")

    def jsonrpc_map(self, **kwargs):
        """ Map of json-rpc available calls.

        :return str:

        """
        return Response(render_method_map(self.dispatcher))

    def _get_request_str(self):
        if self.check_content_type or request.data or not request.form:
            return request.data
        # check_content_type=False: a JSON body sent as form-encoded data is
        # parsed by Flask as a single form key.
        return list(request.form.keys())[0]

    @staticmethod
    def _serialize(s):
        return json_dumps(s, cls=DatetimeDecimalEncoder)


api = JSONRPCAPI()
