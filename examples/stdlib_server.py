"""JSON-RPC server with only the standard library: python examples/stdlib_server.py

json-rpc does no I/O itself, so any transport works; here, http.server.
"""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from methods import dispatcher

from jsonrpc import JSONRPCResponseManager


class JSONRPCHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        response = JSONRPCResponseManager.handle(body, dispatcher)
        if response is None:  # only notifications: nothing to send
            self.send_response(204)
            self.end_headers()
            return
        payload = response.json.encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


if __name__ == "__main__":
    ThreadingHTTPServer(("localhost", 4000), JSONRPCHandler).serve_forever()
