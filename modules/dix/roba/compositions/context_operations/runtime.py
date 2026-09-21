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
                 credentials_request: Api,
                 roba_context: Api) -> None:
        self.context = context
        self.config = config
        self.knot = knot
        self.create_request = create_request
        self.list_request = list_request
        self.credentials_request = credentials_request
        self.target = roba_context

    def execute(self, value: object) -> dict[str, object]:
        result = self.knot.require("execute")(value)
        if not isinstance(result, dict):
            raise TypeError("Norn Knot must return a result mapping")
        return result

    def handle_create(self, value: object) -> object:
        request = self.create_request.require("execute")(value)
        if not isinstance(request, Mapping):
            raise TypeError("request strand must return a mapping")
        configured = self.target.require("set_config")(request["config"])
        if type(configured) is not bool:
            raise TypeError("Context config set must return a boolean")
        return self.target.require("create")(context_id=request["context_id"], name=request["name"])

    def handle_list(self, value: object) -> object:
        request = self.list_request.require("execute")(value)
        if not isinstance(request, Mapping):
            raise TypeError("request strand must return a mapping")
        configured = self.target.require("set_config")(request["config"])
        if type(configured) is not bool:
            raise TypeError("Context config set must return a boolean")
        return self.target.require("list")()

    def handle_credentials(self, value: object) -> object:
        request = self.credentials_request.require("execute")(value)
        if not isinstance(request, Mapping):
            raise TypeError("request strand must return a mapping")
        configured = self.target.require("set_config")(request["config"])
        if type(configured) is not bool:
            raise TypeError("Context config set must return a boolean")
        return self.target.require("credentials")(context_id=request["context_id"])
