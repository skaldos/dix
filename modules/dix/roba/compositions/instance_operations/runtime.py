from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Protocol

from dix.core.composition import CompositionRuntimeContext


class Api(Protocol):
    def require(self, function_id: str) -> Callable[..., object]: ...


class Runtime:
    """Bind concrete Norn requests to exposed native Instance handlers."""

    def __init__(self, *, context: CompositionRuntimeContext,
                 config: Mapping[str, object], knot: Api,
                 create_request: Api, snapshot_request: Api,
                 delete_request: Api, instance: Api) -> None:
        self.context = context
        self.config = config
        self.knot = knot
        self.create_request = create_request
        self.snapshot_request = snapshot_request
        self.delete_request = delete_request
        self.target = instance

    def execute(self, value: object) -> dict[str, object]:
        result = self.knot.require("execute")(value)
        if not isinstance(result, dict):
            raise TypeError("Norn Knot must return a result mapping")
        return result

    def handle_create(self, value: object) -> object:
        request = self.create_request.require("execute")(value)
        if not isinstance(request, Mapping):
            raise TypeError("request strand must return a mapping")
        return self.target.require("create")(
            context_access=request["context_access"], instance_id=request["instance_id"],
            name=request["name"], state=request["state"], timeout=request["timeout"],
        )

    def handle_snapshot(self, value: object) -> object:
        request = self.snapshot_request.require("execute")(value)
        if not isinstance(request, Mapping):
            raise TypeError("request strand must return a mapping")
        return self.target.require("snapshot")(
            context_access=request["context_access"], instance_id=request["instance_id"],
            timeout=request["timeout"],
        )

    def handle_delete(self, value: object) -> object:
        request = self.delete_request.require("execute")(value)
        if not isinstance(request, Mapping):
            raise TypeError("request strand must return a mapping")
        return self.target.require("delete")(
            context_access=request["context_access"], instance_id=request["instance_id"],
            timeout=request["timeout"],
        )
