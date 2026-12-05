"""Dispatcher is used to add methods (functions) to the server.

For usage examples see :meth:`Dispatcher.add_method`

"""

import functools
from collections.abc import Callable, Iterator, Mapping, MutableMapping
from typing import Any, TypeVar, overload

Method = Callable[..., Any]
F = TypeVar("F", bound=Method)


class Dispatcher(MutableMapping[str, Method]):
    """Dictionary like object which maps method_name to method."""

    method_map: dict[str, Method]
    context_arg_for_method: dict[str, str]

    def __init__(self, prototype: object = None) -> None:
        """Build method dispatcher.

        Parameters
        ----------
        prototype : object or dict, optional
            Initial method mapping.

        Examples
        --------

        Init object with method dictionary.

        >>> Dispatcher({"sum": lambda a, b: a + b})
        None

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
        prefix = cls.__name__.lower() + "."
        self.build_method_map(cls(), prefix)

    def add_object(self, obj: object) -> None:
        prefix = obj.__class__.__name__.lower() + "."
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

        Parameters
        ----------
        f : callable
            Callable to be added.
        name : str, optional
            Name to register (the default is function **f** name)
        context_arg : str, optional
            Name to specify the function's argument which will receive
            context data

        Notes
        -----
        When used as a decorator keeps callable object unmodified.

        Examples
        --------

        Use as method

        >>> d = Dispatcher()
        >>> d.add_method(lambda a, b: a + b, name="sum")
        <function __main__.<lambda>>

        Or use as decorator

        >>> d = Dispatcher()
        >>> @d.add_method
            def mymethod(*args, **kwargs):
                print(args, kwargs)

        Or use as a decorator with a different function name
        >>> d = Dispatcher()
        >>> @d.add_method(name="my.method")
            def mymethod(*args, **kwargs):
                print(args, kwargs)

        Or use as a decorator that specifies a context argument name (used by
        JSONRPCResponseManager to add optional context to the method call)
        >>> d = Dispatcher()
        >>> @d.add_method(context_arg="context")
            def mymethod(context):
                print(context)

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
