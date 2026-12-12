""" Test Django Backend."""
from __future__ import absolute_import
import os

try:
    from django.test import TestCase
    try:
        from django.urls import URLPattern as RegexURLPattern  # Django>=2.0
    except ImportError:
        from django.core.urlresolvers import RegexURLPattern  # Django<2.0
except ImportError:
    import unittest
    raise unittest.SkipTest('Django not found for testing')

from ...backend.django import JSONRPCAPI, api
import json
import sys

if sys.version_info < (3, 3):
    from mock import patch
else:
    from unittest.mock import patch


class TestDjangoBackend(TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ['DJANGO_SETTINGS_MODULE'] = \
            'jsonrpc.tests.test_backend_django.settings'
        super(TestDjangoBackend, cls).setUpClass()

    def test_urls(self):
        self.assertTrue(isinstance(api.urls, list))
        for api_url in api.urls:
            self.assertTrue(isinstance(api_url, RegexURLPattern))

    def test_client(self):
        @api.dispatcher.add_method
        def dummy(request):
            return ""

        json_data = {
            "id": "0",
            "jsonrpc": "2.0",
            "method": "dummy",
        }
        response = self.client.post(
            '',
            json.dumps(json_data),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content.decode('utf8'))
        self.assertEqual(data['result'], '')

    def test_positional_args(self):
        @api.dispatcher.add_method
        def positional_args(request, name):
            return name

        json_data = {
            "id": "0",
            "jsonrpc": "2.0",
            "method": "positional_args",
            "params": ["echome!"],
        }
        response = self.client.post(
            '',
            json.dumps(json_data),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content.decode('utf8'))
        self.assertEqual(data['result'], json_data['params'][0])

    def test_nan_result_is_valid_json(self):
        # #198: used to send {"result": NaN}, which is not valid JSON.
        def reject(name):
            raise ValueError(name)

        @api.dispatcher.add_method
        def nan_result(request):
            return float("nan")

        response = self.client.post('', json.dumps({
            "id": "0", "jsonrpc": "2.0", "method": "nan_result",
        }), content_type='application/json')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content.decode('utf8'), parse_constant=reject)
        self.assertEqual(data["error"]["code"], -32603)

    def test_unserializable_result_is_json_rpc_error(self):
        # #139 / #46: used to raise TypeError, i.e. HTTP 500.
        @api.dispatcher.add_method
        def unserializable(request):
            return object()

        response = self.client.post('', json.dumps({
            "id": "0", "jsonrpc": "2.0", "method": "unserializable",
        }), content_type='application/json')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content.decode('utf8'))
        self.assertEqual(data["error"]["code"], -32603)
        self.assertEqual(data["id"], "0")

    def test_resource_map_escapes_html(self):
        @api.dispatcher.add_method
        def xss(request):
            """ <script>alert(1)</script> & co"""

        data = self.client.get('/map').content.decode('utf8')
        self.assertNotIn("<script>", data)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt; &amp; co", data)

    def test_invalid_utf8_is_parse_error(self):
        # Used to raise UnicodeDecodeError, i.e. HTTP 500.
        response = self.client.post(
            '', b'\xff\xfe', content_type='application/json')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content.decode('utf8'))
        self.assertEqual(data['error']['code'], -32700)

    def test_invalid_request_is_parsed_once(self):
        from ...jsonrpc import JSONRPCRequest
        with patch.object(JSONRPCRequest, 'from_data',
                          wraps=JSONRPCRequest.from_data) as from_data:
            response = self.client.post(
                '', '{"jsonrpc": "2.0", "method": 1, "id": 1}',
                content_type='application/json')
        self.assertEqual(from_data.call_count, 1)
        data = json.loads(response.content.decode('utf8'))
        self.assertEqual(data['error']['code'], -32600)

    def test_batch_with_invalid_element(self):
        @api.dispatcher.add_method
        def upper(request, name):
            return name.upper()

        response = self.client.post('', json.dumps([
            {"jsonrpc": "2.0", "method": "upper", "params": ["a"], "id": 1},
            1,
        ]), content_type='application/json')
        data = json.loads(response.content.decode('utf8'))
        self.assertEqual(data[0]["result"], "A")
        self.assertEqual(data[1]["error"]["code"], -32600)

    def test_notification_has_empty_body(self):
        # Used to send the body "None" (not JSON).
        for body in ('{"jsonrpc": "2.0", "method": "dummy"}',
                     '{"method": "dummy", "params": [], "id": null}'):
            @api.dispatcher.add_method
            def dummy(request):
                return ""

            response = self.client.post(
                '', body, content_type='application/json')
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.content, b'')

    def test_rpc10_empty_params(self):
        # Used to fail with HTTP 500: [] was replaced by {} before injecting
        # the request, and 1.0 params can't be an object.
        @api.dispatcher.add_method
        def no_args(request):
            return "ok"

        response = self.client.post(
            '', '{"method": "no_args", "params": [], "id": 1}',
            content_type='application/json')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content.decode('utf8'))
        self.assertEqual(data, {"result": "ok", "error": None, "id": 1})

    def test_method_not_allowed(self):
        response = self.client.get(
            '',
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 405, "Should allow only POST")

    def test_invalid_request(self):
        response = self.client.post(
            '',
            '{',
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content.decode('utf8'))
        self.assertEqual(data['error']['code'], -32700)
        self.assertEqual(data['error']['message'], 'Parse error')

    def test_resource_map(self):
        response = self.client.get('/map')
        self.assertEqual(response.status_code, 200)
        data = response.content.decode('utf8')
        self.assertIn("JSON-RPC map", data)

    def test_method_not_allowed_prefix(self):
        response = self.client.get(
            '/prefix/',
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 405)

    def test_resource_map_prefix(self):
        response = self.client.get('/prefix/map')
        self.assertEqual(response.status_code, 200)

    def test_url_arguments(self):
        # #80: arguments captured by the URL pattern that includes api.urls
        # are passed to the views, which raised TypeError.
        @api.dispatcher.add_method
        def url_arguments(request):
            match = request.resolver_match
            return [list(match.args), match.kwargs]

        for prefix, expected in (('/tenant/acme/', [[], {'tenant': 'acme'}]),
                                 ('/positional/acme/', [['acme'], {}])):
            response = self.client.post(prefix, json.dumps({
                "id": "0", "jsonrpc": "2.0", "method": "url_arguments",
            }), content_type='application/json')
            self.assertEqual(response.status_code, 200)
            data = json.loads(response.content.decode('utf8'))
            self.assertEqual(data['result'], expected)

            response = self.client.get(prefix + 'map')
            self.assertEqual(response.status_code, 200)

    def test_empty_initial_dispatcher(self):
        class SubDispatcher(type(api.dispatcher)):
            pass

        custom_dispatcher = SubDispatcher()
        custom_api = JSONRPCAPI(custom_dispatcher)
        self.assertEqual(type(custom_api.dispatcher), SubDispatcher)
        self.assertEqual(id(custom_api.dispatcher), id(custom_dispatcher))

    def test_batch_request(self):
        @api.dispatcher.add_method
        def upper(request, name):
            return name.upper()

        json_data = [{
            "id": "0",
            "jsonrpc": "2.0",
            "method": "upper",
            "params": ["hello"],
        }, {
            "id": "1",
            "jsonrpc": "2.0",
            "method": "upper",
            "params": ["world"],
        }]
        response = self.client.post(
            '',
            json.dumps(json_data),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content.decode('utf8'))
        self.assertEqual(len(data), len(json_data))
        self.assertEqual(data[0]['result'], json_data[0]['params'][0].upper())
