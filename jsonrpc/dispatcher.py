"""Dispatcher is used to add methods (functions) to the server.

For usage examples see :meth:`Dispatcher.add_method`

"""

import functools
import warnings
from collections.abc import Callable, Iterator, Mapping, MutableMapping
from typing import Any, TypeVar, overload

Method = Callable[..., Any]

#: Method names starting with this are reserved by the JSON-RPC 2.0
#: specification "for rpc-internal methods and extensions", such as
#: OpenRPC's ``rpc.discover``; register them explicitly by name.
RESERVED_PREFIX = "rpc."
F = TypeVar("F", bound=Method)


def _class_prefix(cls: type) -> str:
    """The method prefix add_class and add_object derive from a class name."""
    prefix = cls.__name__.lower() + "."
    if prefix == RESERVED_PREFIX:
        # A class named Rpc or RPC would put ordinary methods into the
        # namespace the specification reserves; register extensions by name.
        warnings.warn(
            f"methods of {cls.__name__} are registered as {RESERVED_PREFIX}*, "
            "which the JSON-RPC specification reserves for rpc-internal methods "
            "and extensions; use add_dict(..., prefix=...) with another prefix, "
            'or add_method(name="rpc....") for an extension',
            UserWarning,
            stacklevel=3,
        )
    return prefix


class Dispatcher(MutableMapping[str, Method]):
    """Dictionary like object which maps method_name to method."""

    method_map: dict[str, Method]
    context_arg_for_method: dict[str, str]

    def __init__(self, prototype: object = None) -> None:
        """Build a method dispatcher.

        Args:
            prototype: Initial methods: a dict of name to callable, or an
                object whose public methods are added.

        Example:
            >>> d = Dispatcher({"sum": lambda a, b: a + b})
            >>> d["sum"](1, 2)
            3
        """
        self.method_map = {}
        self.context_arg_for_method = {}

        if prototype is not None:
            self.build_method_map(prototype)

    def __getitem__(self, key: str) -> Method:
        return self.method_map[key]

    def __setitem__(self, key: str, value: Method) -> None:
        self.method_map[key] = value

    def __delitem__(self, key: str) -> None:
        del self.method_map[key]
        self.context_arg_for_method.pop(key, None)

    def __len__(self) -> int:
        return len(self.method_map)

    def __iter__(self) -> Iterator[str]:
        return iter(self.method_map)

    def __repr__(self) -> str:
        return repr(self.method_map)

    def add_class(self, cls: type) -> None:
        prefix = _class_prefix(cls)
        self.build_method_map(cls(), prefix)

    def add_object(self, obj: object) -> None:
        prefix = _class_prefix(type(obj))
        self.build_method_map(obj, prefix)

    # The parameter name shadows the builtin; kept because callers may pass
    # it by keyword.
    def add_dict(self, dict: Mapping[str, Any], prefix: str = "") -> None:
        if prefix:
            prefix += "."
        self.build_method_map(dict, prefix)

    @overload
    def add_method(
        self, f: F, name: str | None = None, context_arg: str | None = None
    ) -> F: ...

    @overload
    def add_method(
        self,
        f: None = None,
        name: str | None = None,
        context_arg: str | None = None,
    ) -> Callable[[F], F]: ...

    def add_method(
        self,
        f: F | None = None,
        name: str | None = None,
        context_arg: str | None = None,
    ) -> F | Callable[[F], F]:
        """Add a method to the dispatcher.

        Works as a plain call and as a decorator, with or without arguments.
        As a decorator it returns the function unchanged.

        Args:
            f: Callable to add.
            name: Name to register; defaults to the function's ``__name__``.
            context_arg: Name of the function's argument that receives the
                ``context`` passed to ``JSONRPCResponseManager.handle``.

        Examples:
            As a call:

            >>> d = Dispatcher()
            >>> add = d.add_method(lambda a, b: a + b, name="sum")
            >>> d["sum"](1, 2)
            3

            As a decorator:

            >>> @d.add_method
            ... def echo(value):
            ...     return value
            >>> "echo" in d
            True

            Under a different name:

            >>> @d.add_method(name="math.mul")
            ... def mul(a, b):
            ...     return a * b
            >>> d["math.mul"](2, 3)
            6

            With a context argument:

            >>> @d.add_method(context_arg="context")
            ... def whoami(context):
            ...     return context["user"]
            >>> d.context_arg_for_method["whoami"]
            'context'
        """
        if f is None:
            # Used as @add_method(name=..., context_arg=...).
            return functools.partial(
                self.add_method, name=name, context_arg=context_arg
            )

        name = name or f.__name__
        self.method_map[name] = f
        if context_arg:
            self.context_arg_for_method[name] = context_arg
        return f

    def build_method_map(self, prototype: object, prefix: str = "") -> None:
        """Add prototype methods to the dispatcher.

        Parameters
        ----------
        prototype : object or dict
            Initial method mapping.
            If given prototype is a dictionary then all callable objects will
            be added to dispatcher.
            If given prototype is an object then all public methods will
            be used.
        prefix: string, optional
            Prefix of methods

        """
        if isinstance(prototype, dict):
            methods: dict[str, Any] = prototype
        else:
            methods = {
                attr: getattr(prototype, attr)
                for attr in dir(prototype)
                if not attr.startswith("_")
            }

        for attr, method in methods.items():
            if callable(method):
                self[prefix + attr] = method
