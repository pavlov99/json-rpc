Exceptions
==========

According to specification, error code should be in response message. Http
server should respond with status code 200, even if there is an error.

JSON-RPC Errors
---------------

Errors are exceptions: raise one in a method and the manager returns it as the error
response. They are defined in :mod:`jsonrpc.errors` and importable from :mod:`jsonrpc`.

.. code-block:: python

    from jsonrpc import InvalidParams, JSONRPCError, dispatcher

    class InsufficientFunds(JSONRPCError):
        CODE = 1001
        MESSAGE = "Insufficient funds"

    @dispatcher.add_method
    def withdraw(amount):
        if amount <= 0:
            raise InvalidParams("amount must be positive", data={"amount": amount})
        raise InsufficientFunds(data={"balance": 0})

JSON-RPC has several predefined errors, each with a reserved code. Application errors use
codes outside -32768 to -32000.

+------------------+------------------+------------------------------------------------------------------------------------------------------+
| Code             | Message          | Meaning                                                                                              |
+------------------+------------------+------------------------------------------------------------------------------------------------------+
| -32700           | Parse error      | Invalid JSON was received by the server.An error occurred on the server while parsing the JSON text. |
+------------------+------------------+------------------------------------------------------------------------------------------------------+
| -32600           | Invalid Request  | The JSON sent is not a valid Request object.                                                         |
+------------------+------------------+------------------------------------------------------------------------------------------------------+
| -32601           | Method not found | The method does not exist / is not available.                                                        |
+------------------+------------------+------------------------------------------------------------------------------------------------------+
| -32602           | Invalid params   | Invalid method parameter(s).                                                                         |
+------------------+------------------+------------------------------------------------------------------------------------------------------+
| -32603           | Internal error   | Internal JSON-RPC error.                                                                             |
+------------------+------------------+------------------------------------------------------------------------------------------------------+
| -32000 to -32099 | Server error     | Reserved for implementation-defined server-errors.                                                   |
+------------------+------------------+------------------------------------------------------------------------------------------------------+

Any other exception raised by a method is returned as a Server error (-32000); a
``TypeError`` caused by params that don't match the method's signature is returned as
Invalid params (-32602).

.. automodule:: jsonrpc.errors
    :members:

1.x names
---------

The names in :mod:`jsonrpc.exceptions` (``JSONRPCInvalidParams``, ``JSONRPCServerError``,
...) are the same classes. ``JSONRPCDispatchException(code, message, data)`` still works
and is a :class:`~jsonrpc.errors.JSONRPCError`.

.. versionchanged:: 2.0
   Errors are ``Exception`` subclasses and can be raised directly.
