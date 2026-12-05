Exceptions
==========

According to specification, error code should be in response message. Http
server should respond with status code 200, even if there is an error.

JSON-RPC Errors
---------------

Errors are exceptions: raise one in a method and the manager returns it as the error
response. They are defined in :mod:`jsonrpc.errors`.

.. code-block:: python

    from jsonrpc import Dispatcher, errors

    dispatcher = Dispatcher()

    class InsufficientFundsError(errors.JSONRPCError):
        CODE = 1001
        MESSAGE = "Insufficient funds"

    @dispatcher.add_method
    def withdraw(amount):
        if amount <= 0:
            raise errors.InvalidParamsError(
                "amount must be positive", data={"amount": amount}
            )
        raise InsufficientFundsError(data={"balance": 0})

Every error class ends in ``Error``; name application errors the same way. Using
``errors.ParseError`` rather than importing the bare name avoids clashes with other
libraries' ``ParseError`` or ``InternalError``. The names are also importable from
:mod:`jsonrpc`.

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
...) are deprecated aliases of the same classes, kept for all of 2.x.
``JSONRPCDispatchException(code, message, data)`` still works and is a
:class:`~jsonrpc.errors.JSONRPCError`. ``JSONRPCException``, which was a second base
class, is now ``JSONRPCError``.

.. versionchanged:: 2.0
   Errors are ``Exception`` subclasses and can be raised directly.
