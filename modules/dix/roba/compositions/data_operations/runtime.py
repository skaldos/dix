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
                 get_request: Api,
                 set_request: Api,
                 delete_request: Api,
                 data: Api) -> None:
        self.context = context
        self.config = config
        self.knot = knot
        self.get_request = get_request
        self.set_request = set_request
        self.delete_request = delete_request
        self.target = data

    def execute(self, value: object) -> dict[str, object]:
        result = self.knot.require("execute")(value)
        if not isinstance(result, dict):
            raise TypeError("Norn Knot must return a result mapping")
        return result

    def handle_get(self, value: object) -> object:
        request = self.get_request.require("execute")(value)
        if not isinstance(request, Mapping):
            raise TypeError("request strand must return a mapping")
        return self.target.require("get")(access=request["access"], key=request["key"], instance_id=request["instance_id"], timeout=request["timeout"])

    def handle_set(self, value: object) -> object:
        request = self.set_request.require("execute")(value)
        if not isinstance(request, Mapping):
            raise TypeError("request strand must return a mapping")
        return self.target.require("set")(access=request["access"], key=request["key"], value=request["value"], instance_id=request["instance_id"], timeout=request["timeout"])

    def handle_delete(self, value: object) -> object:
        request = self.delete_request.require("execute")(value)
        if not isinstance(request, Mapping):
            raise TypeError("request strand must return a mapping")
        return self.target.require("delete")(access=request["access"], key=request["key"], instance_id=request["instance_id"], timeout=request["timeout"])
