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

# Flask is supported only for python2 and python3.3+
if sys.version_info < (3, 0) or sys.version_info >= (3, 3):
    try:
        from flask import Flask
    except ImportError:
        raise unittest.SkipTest('Flask not found for testing')

    from ...backend.flask import JSONRPCAPI, api

    @api.dispatcher.add_method
    def dummy():
        return ""


@unittest.skipIf((3, 0) <= sys.version_info < (3, 3),
                 'Flask does not support python 3.0 - 3.2')
class TestFlaskBackend(unittest.TestCase):
    REQUEST = json.dumps({
        "id": "0",
        "jsonrpc": "2.0",
        "method": "dummy",
    })

    def setUp(self):
        self.client = self._get_test_client(JSONRPCAPI())

    def _get_test_client(self, api):
        @api.dispatcher.add_method
        def dummy():
            return ""

        app = Flask(__name__)
        app.config["TESTING"] = True
        app.register_blueprint(api.as_blueprint())
        return app.test_client()

    def test_client(self):
        response = self.client.post(
            '/',
            data=self.REQUEST,
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data.decode('utf8'))
        self.assertEqual(data['result'], '')

    def test_nan_result_is_valid_json(self):
        # #198: used to send {"result": NaN}, which is not valid JSON.
        def reject(name):
            raise ValueError(name)

        api = JSONRPCAPI()

        @api.dispatcher.add_method
        def nan_result():
            return float("nan")

        client = self._get_test_client(api)

        response = client.post('/', data=json.dumps({
            "id": "0", "jsonrpc": "2.0", "method": "nan_result",
        }), content_type='application/json')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data.decode('utf8'), parse_constant=reject)
        self.assertEqual(data["error"]["code"], -32603)

    def test_unserializable_result_is_json_rpc_error(self):
        # #139: used to raise TypeError, i.e. HTTP 500.
        api = JSONRPCAPI()

        @api.dispatcher.add_method
        def unserializable():
            return object()

        client = self._get_test_client(api)
        response = client.post('/', data=json.dumps({
            "id": "0", "jsonrpc": "2.0", "method": "unserializable",
        }), content_type='application/json')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data.decode('utf8'))
        self.assertEqual(data["error"]["code"], -32603)
        self.assertEqual(data["id"], "0")

    def test_resource_map_escapes_html(self):
        api = JSONRPCAPI()

        @api.dispatcher.add_method
        def xss():
            """ <script>alert(1)</script> & co"""

        data = self._get_test_client(api).get('/map').data.decode('utf8')
        self.assertNotIn("<script>", data)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt; &amp; co", data)

    def test_invalid_utf8_is_parse_error(self):
        response = self.client.post(
            '/', data=b'\xff\xfe', content_type='application/json')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data.decode('utf8'))
        self.assertEqual(data['error']['code'], -32700)

    def test_invalid_request_is_parsed_once(self):
        from ...jsonrpc import JSONRPCRequest
        with patch.object(JSONRPCRequest, 'from_data',
                          wraps=JSONRPCRequest.from_data) as from_data:
            response = self.client.post(
                '/', data='{"jsonrpc": "2.0", "method": 1, "id": 1}',
                content_type='application/json')
        self.assertEqual(from_data.call_count, 1)
        data = json.loads(response.data.decode('utf8'))
        self.assertEqual(data['error']['code'], -32600)

    def test_notification_has_empty_body(self):
        for body in ('{"jsonrpc": "2.0", "method": "dummy"}',
                     '{"method": "dummy", "params": [], "id": null}'):
            response = self.client.post(
                '/', data=body, content_type='application/json')
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.data, b'')

    def test_method_not_allowed(self):
        response = self.client.get(
            '/',
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 405, "Should allow only POST")

    def test_parse_error(self):
        response = self.client.post(
            '/',
            data='{',
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data.decode('utf8'))
        self.assertEqual(data['error']['code'], -32700)
        self.assertEqual(data['error']['message'], 'Parse error')

    def test_wrong_content_type(self):
        # #140: check_content_type (default True) is enforced.
        for content_type in ('application/x-www-form-urlencoded',
                             'text/plain', 'multipart/form-data', None):
            kwargs = {'data': self.REQUEST}
            if content_type:
                kwargs['content_type'] = content_type
            response = self.client.post('/', **kwargs)
            self.assertEqual(response.status_code, 415, content_type)
            self.assertIn(b'application/json', response.data)

    def test_json_content_types(self):
        for content_type in ('application/json',
                             'application/json; charset=utf-8',
                             'Application/JSON',
                             'application/json-rpc',
                             'application/jsonrequest'):
            response = self.client.post(
                '/', data=self.REQUEST, content_type=content_type)
            self.assertEqual(response.status_code, 200, content_type)
            data = json.loads(response.data.decode('utf8'))
            self.assertEqual(data['result'], '')

    def test_not_check_content_type_text_plain_and_empty(self):
        client = self._get_test_client(JSONRPCAPI(check_content_type=False))
        response = client.post(
            '/', data=self.REQUEST, content_type='text/plain')
        self.assertEqual(json.loads(response.data.decode('utf8'))['result'],
                         '')

        # No body at all: Parse error, not an IndexError (HTTP 500).
        response = client.post('/')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data.decode('utf8'))
        self.assertEqual(data['error']['code'], -32700)

    def test_invalid_request(self):
        response = self.client.post(
            '/',
            data='{"method": "dummy", "id": 1}',
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data.decode('utf8'))
        self.assertEqual(data['error']['code'], -32600)
        self.assertEqual(data['error']['message'], 'Invalid Request')

    def test_method_not_found(self):
        data = {
            "jsonrpc": "2.0",
            "method": "dummy2",
            "id": 1
        }
        response = self.client.post(
            '/',
            data=json.dumps(data),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data.decode('utf8'))
        self.assertEqual(data['error']['code'], -32601)
        self.assertEqual(data['error']['message'], 'Method not found')

    def test_invalid_parameters(self):
        data = {
            "jsonrpc": "2.0",
            "method": "dummy",
            "params": [42],
            "id": 1
        }
        response = self.client.post(
            '/',
            data=json.dumps(data),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data.decode('utf8'))
        self.assertEqual(data['error']['code'], -32602)
        self.assertEqual(data['error']['message'], 'Invalid params')

    def test_resource_map(self):
        response = self.client.get('/map')
        self.assertEqual(response.status_code, 200)
        self.assertTrue("JSON-RPC map" in response.data.decode('utf8'))

    def test_method_not_allowed_prefix(self):
        response = self.client.get(
            '/',
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 405)

    def test_resource_map_prefix(self):
        response = self.client.get('/map')
        self.assertEqual(response.status_code, 200)

    def test_url_variables(self):
        # #80: a blueprint registered with a variable in its subdomain or
        # url_prefix passes it to the views, which raised TypeError.
        from flask import request

        api = JSONRPCAPI()

        @api.dispatcher.add_method
        def view_args():
            return request.view_args

        app = Flask(__name__, subdomain_matching=True)
        app.config["TESTING"] = True
        app.config["SERVER_NAME"] = "example.com"
        app.register_blueprint(api.as_blueprint(), subdomain='<tenant>',
                               url_prefix='/<version>')
        client = app.test_client()

        response = client.post('/v1/', data=json.dumps({
            "id": "0", "jsonrpc": "2.0", "method": "view_args",
        }), content_type='application/json',
            base_url='http://acme.example.com')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data.decode('utf8'))
        self.assertEqual(data['result'], {'tenant': 'acme', 'version': 'v1'})

        response = client.get('/v1/map', base_url='http://acme.example.com')
        self.assertEqual(response.status_code, 200)

    def test_as_view(self):
        api = JSONRPCAPI()
        with patch.object(api, 'jsonrpc') as mock_jsonrpc:
            self.assertIs(api.as_view(), mock_jsonrpc)

    def test_not_check_content_type(self):
        client = self._get_test_client(JSONRPCAPI(check_content_type=False))
        response = client.post(
            '/',
            data=self.REQUEST,
        )
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data.decode('utf8'))
        self.assertEqual(data['result'], '')

    def test_check_content_type(self):
        client = self._get_test_client(JSONRPCAPI(check_content_type=False))
        response = client.post(
            '/',
            data=self.REQUEST,
            content_type="application/x-www-form-urlencoded"
        )
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data.decode('utf8'))
        self.assertEqual(data['result'], '')

    def test_empty_initial_dispatcher(self):
        class SubDispatcher(type(api.dispatcher)):
            pass

        custom_dispatcher = SubDispatcher()
        custom_api = JSONRPCAPI(custom_dispatcher)
        self.assertEqual(type(custom_api.dispatcher), SubDispatcher)
        self.assertEqual(id(custom_api.dispatcher), id(custom_dispatcher))
