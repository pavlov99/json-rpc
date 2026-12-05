"""JSON-RPC client with requests: python examples/client.py

Start a server first (examples/server.py or examples/stdlib_server.py).
requests is not a dependency of json-rpc: pip install requests.
"""

import requests

URL = "http://localhost:4000/"


def call(method, params=None, request_id=1):
    payload = {"jsonrpc": "2.0", "method": method, "id": request_id}
    if params is not None:
        payload["params"] = params
    # json= sends Content-Type: application/json
    return requests.post(URL, json=payload).json()


def main():
    assert call("echo", ["hello"])["result"] == "hello"
    assert call("add", [1, 2])["result"] == 3
    assert call("greet", {"name": "Ada"})["result"] == "Hello, Ada!"

    # Wrong params for the method's signature: Invalid params.
    assert call("add", [1])["error"]["code"] == -32602

    # Errors raised by the method.
    error = call("withdraw", ["alice", -5])["error"]
    assert error == {
        "code": -32602,
        "message": "amount must be positive",
        "data": {"amount": -5},
    }
    error = call("withdraw", ["alice", 100])["error"]
    assert error == {
        "code": 1001,
        "message": "Insufficient funds",
        "data": {"balance": 10},
    }

    # Batch: one HTTP request, one response per call.
    batch = [
        {"jsonrpc": "2.0", "method": "add", "params": [1, 2], "id": 1},
        {"jsonrpc": "2.0", "method": "echo", "params": ["note"]},  # notification
        {"jsonrpc": "2.0", "method": "missing", "id": 2},
    ]
    responses = requests.post(URL, json=batch).json()
    assert [r.get("result", r.get("error", {}).get("code")) for r in responses] == [
        3,
        -32601,
    ]
    print("all calls returned the expected responses")


if __name__ == "__main__":
    main()
