"""JSON-RPC server with only the standard library: python examples/stdlib_server.py

json-rpc does no I/O itself, so any transport works; here, http.server with
the 2.0 Server.
"""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from methods import dispatcher

from jsonrpc import Server

server = Server(dispatcher)


class JSONRPCHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        response = server.handle(body)
        if response.close:  # invalid JSON-RPC 1.0 request
            self.send_response(400)
            self.end_headers()
            return
        if response.body is None:  # only notifications: nothing to send
            self.send_response(204)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(response.body)))
        self.end_headers()
        self.wfile.write(response.body)


if __name__ == "__main__":
    ThreadingHTTPServer(("localhost", 4000), JSONRPCHandler).serve_forever()
