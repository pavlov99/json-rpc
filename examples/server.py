"""JSON-RPC server with Werkzeug: python examples/server.py

Werkzeug is not a dependency of json-rpc: pip install werkzeug.
Every URL path is handled the same way.
"""

from methods import dispatcher
from werkzeug.serving import run_simple
from werkzeug.wrappers import Request, Response

from jsonrpc import JSONRPCResponseManager


@Request.application
def application(request):
    response = JSONRPCResponseManager.handle(request.get_data(), dispatcher)
    if response is None:  # only notifications: nothing to send
        return Response(status=204)
    return Response(response.json, mimetype="application/json")


if __name__ == "__main__":
    run_simple("localhost", 4000, application)
