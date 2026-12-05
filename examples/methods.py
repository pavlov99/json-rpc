"""Methods shared by the example servers."""

from jsonrpc import Dispatcher, errors

dispatcher = Dispatcher()


class InsufficientFundsError(errors.JSONRPCError):
    """An application error: its own code and default message."""

    CODE = 1001
    MESSAGE = "Insufficient funds"


BALANCE = {"alice": 10}


@dispatcher.add_method
def echo(value):
    return value


@dispatcher.add_method
def add(a, b):
    return a + b


@dispatcher.add_method(name="greet")
def greeting(name, greeting="Hello"):
    return f"{greeting}, {name}!"


@dispatcher.add_method
def withdraw(account, amount):
    if amount <= 0:
        raise errors.InvalidParamsError(
            "amount must be positive", data={"amount": amount}
        )
    if amount > BALANCE.get(account, 0):
        raise InsufficientFundsError(data={"balance": BALANCE.get(account, 0)})
    BALANCE[account] -= amount
    return BALANCE[account]
