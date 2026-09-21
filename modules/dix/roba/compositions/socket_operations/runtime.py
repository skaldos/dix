from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Protocol

from dix.core.composition import CompositionRuntimeContext


class Api(Protocol):
    def require(self, function_id: str) -> Callable[..., object]: ...


class Runtime:
    """Bind typed owner-local Norn requests to exposed ROBA handlers."""

    def __init__(self, *, context: CompositionRuntimeContext,
                 config: Mapping[str, object], knot: Api,
                 create_request: Api,
                 list_request: Api,
                 info_request: Api,
                 access_request: Api,
                 delete_request: Api,
                 socket: Api) -> None:
        self.context = context
        self.config = config
        self.knot = knot
        self.create_request = create_request
        self.list_request = list_request
        self.info_request = info_request
        self.access_request = access_request
        self.delete_request = delete_request
        self.target = socket

    def execute(self, value: object) -> dict[str, object]:
        result = self.knot.require("execute")(value)
        if not isinstance(result, dict):
            raise TypeError("Norn Knot must return a result mapping")
        return result

    def handle_create(self, value: object) -> object:
        request = self.create_request.require("execute")(value)
        if not isinstance(request, Mapping):
            raise TypeError("request strand must return a mapping")
        return self.target.require("create")(context_access=request["context_access"], socket_id=request["socket_id"], name=request["name"], read=request["read"], write=request["write"], manage=request["manage"], grant=request["grant"], timeout=request["timeout"])

    def handle_list(self, value: object) -> object:
        request = self.list_request.require("execute")(value)
        if not isinstance(request, Mapping):
            raise TypeError("request strand must return a mapping")
        return self.target.require("list")(context_access=request["context_access"], timeout=request["timeout"])

    def handle_info(self, value: object) -> object:
        request = self.info_request.require("execute")(value)
        if not isinstance(request, Mapping):
            raise TypeError("request strand must return a mapping")
        return self.target.require("info")(context_access=request["context_access"], socket_id=request["socket_id"], timeout=request["timeout"])

    def handle_access(self, value: object) -> object:
        request = self.access_request.require("execute")(value)
        if not isinstance(request, Mapping):
            raise TypeError("request strand must return a mapping")
        return self.target.require("access")(context_access=request["context_access"], socket_id=request["socket_id"], read=request["read"], write=request["write"], manage=request["manage"], grant=request["grant"], timeout=request["timeout"])

    def handle_delete(self, value: object) -> object:
        request = self.delete_request.require("execute")(value)
        if not isinstance(request, Mapping):
            raise TypeError("request strand must return a mapping")
        return self.target.require("delete")(context_access=request["context_access"], socket_id=request["socket_id"], timeout=request["timeout"])
