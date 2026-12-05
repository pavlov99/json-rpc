import copy
import json
import logging
from collections.abc import Callable, Mapping, MutableMapping
from typing import Any, ClassVar, TypeAlias

from .base import JSONRPCBaseResponse
from .errors import JSONRPCError
from .exceptions import (
    JSONRPCInvalidParams,
    JSONRPCInvalidRequest,
    JSONRPCInvalidRequestException,
    JSONRPCMethodNotFound,
    JSONRPCParseError,
    JSONRPCServerError,
)
from .jsonrpc import JSONRPCRequest
from .jsonrpc1 import JSONRPC10Request, JSONRPC10Response
from .jsonrpc2 import (
    JSONRPC20BatchRequest,
    JSONRPC20BatchResponse,
    JSONRPC20Request,
    JSONRPC20Response,
)
from .utils import is_invalid_params

logger = logging.getLogger(__name__)

Request: TypeAlias = JSONRPC10Request | JSONRPC20Request | JSONRPC20BatchRequest
Response: TypeAlias = JSONRPC10Response | JSONRPC20Response | JSONRPC20BatchResponse


class JSONRPCResponseManager:
    """JSON-RPC response manager.

    Method brings syntactic sugar into library. Given dispatcher it handles
    request (both single and batch) and handles errors.
    Request could be handled in parallel, it is server responsibility.

    :param str request_str: json string. Will be converted into
        JSONRPC20Request, JSONRPC20BatchRequest or JSONRPC10Request

    :param dict dispatcher: dict<function_name:function>.

    """

    RESPONSE_CLASS_MAP: ClassVar[dict[str, type[JSONRPCBaseResponse]]] = {
        "1.0": JSONRPC10Response,
        "2.0": JSONRPC20Response,
    }

    @classmethod
    def handle(
        cls,
        request_str: str | bytes,
        dispatcher: Mapping[str, Callable[..., Any]],
        context: MutableMapping[str, Any] | None = None,
    ) -> Response | None:
        request, error = cls.parse_request(request_str)
        if request is None:
            return error

        return cls.handle_request(request, dispatcher, context)

    @classmethod
    def parse_request(
        cls, request_str: str | bytes
    ) -> tuple[Request, None] | tuple[None, JSONRPC20Response]:
        """Parse a JSON-RPC request (single or batch) from str or bytes.

        :return tuple (request, error): the parsed request and None, or None
            and a JSON-RPC 2.0 response with a Parse error (-32700) or
            Invalid Request (-32600) error.

        .. versionadded: 1.15.2

        """
        try:
            if isinstance(request_str, bytes):
                request_str = request_str.decode("utf-8")
            data = json.loads(request_str)
        except (TypeError, ValueError):  # incl. UnicodeDecodeError
            return None, JSONRPC20Response(error=JSONRPCParseError()._data)

        try:
            request = JSONRPCRequest.from_data(data)
        except JSONRPCInvalidRequestException:
            return None, JSONRPC20Response(error=JSONRPCInvalidRequest()._data)

        return request, None

    @classmethod
    def handle_request(
        cls,
        request: Request,
        dispatcher: Mapping[str, Callable[..., Any]],
        context: MutableMapping[str, Any] | None = None,
    ) -> Response | None:
        """Handle request data.

        At this moment request has correct jsonrpc format.

        :param dict request: data parsed from request_str.
        :param jsonrpc.dispatcher.Dispatcher dispatcher:

        .. versionadded: 1.8.0

        """
        if isinstance(request, JSONRPC20BatchRequest):
            responses = cls._get_batch_responses(request, dispatcher, context)
        else:
            responses = [
                r
                for r in cls._get_responses([request], dispatcher, context)
                if r is not None
            ]

        # notifications
        if not responses:
            return None

        if isinstance(request, JSONRPC20BatchRequest):
            response = JSONRPC20BatchResponse(*responses)
            response.request = request
            return response
        else:
            return responses[0]

    @classmethod
    def _get_batch_responses(cls, batch, dispatcher, context=None):
        """Responses for a batch, in the order of its elements.

        Invalid elements (batch.invalid_responses) keep their position.

        .. versionadded: 1.15.2

        """
        invalid = dict(getattr(batch, "invalid_responses", ()))
        requests = iter(batch.requests)
        responses = []
        for position in range(len(batch.requests) + len(invalid)):
            if position in invalid:
                responses.append(invalid[position])
                continue
            responses.extend(
                r
                for r in cls._get_responses([next(requests)], dispatcher, context)
                if r is not None
            )
        return responses

    @classmethod
    def _make_response(cls, request, **kwargs):
        """Response to request, or None for a notification."""
        if request.is_notification:
            # No response is sent, so none is built: a JSON-RPC 1.0 response
            # can't have a null id (#176).
            return None

        response = cls.RESPONSE_CLASS_MAP[request.JSONRPC_VERSION](
            _id=request._id, **kwargs
        )
        response.request = request
        return response

    @classmethod
    def _get_responses(cls, requests, dispatcher, context=None):
        """Response to each single JSON-RPC Request.

        :return iterator(JSONRPC20Response):

        .. versionadded: 1.9.0
          TypeError inside the function is distinguished from Invalid Params.

        """
        for request in requests:
            output = None
            try:
                method = dispatcher[request.method]
            except KeyError:
                output = cls._make_response(
                    request, error=JSONRPCMethodNotFound()._data
                )
            else:
                # Copy, so that neither the request params nor the caller's
                # context dict are modified, and each call in a batch gets
                # its own "request".
                kwargs = dict(request.kwargs)
                try:
                    if context is not None:
                        context_arg = dispatcher.context_arg_for_method.get(
                            request.method
                        )
                        if context_arg:
                            call_context = copy.copy(context)
                            call_context["request"] = request
                            kwargs[context_arg] = call_context
                    result = method(*request.args, **kwargs)
                except JSONRPCError as e:
                    # Raised by the method: InvalidParams(...), an application
                    # error class, JSONRPCDispatchException, ...
                    output = cls._make_response(request, error=e._data)
                except Exception as e:
                    data = {
                        "type": e.__class__.__name__,
                        "args": e.args,
                        "message": str(e),
                    }

                    logger.exception(f"API Exception: {data}")

                    # Check the params the method was called with, including
                    # the context argument.
                    if isinstance(e, TypeError) and is_invalid_params(
                        method, *request.args, **kwargs
                    ):
                        output = cls._make_response(
                            request, error=JSONRPCInvalidParams(data=data)._data
                        )
                    else:
                        output = cls._make_response(
                            request, error=JSONRPCServerError(data=data)._data
                        )
                else:
                    output = cls._make_response(request, result=result)
            finally:
                if not request.is_notification:
                    yield output
