from __future__ import annotations

from collections.abc import Mapping


class Runtime:
    """Own one Knot and expose its validated handlers independently."""

    def __init__(
        self,
        *,
        context: object,
        config: Mapping[str, object],
        manager: object,
        knot: object,
        create_request: object,
        create_context_request: object,
        assign_request: object,
        rebind_request: object,
        detach_request: object,
    ) -> None:
        self.manager, self.knot = manager, knot
        self.create_request = create_request
        self.create_context_request = create_context_request
        self.assign_request = assign_request
        self.rebind_request = rebind_request
        self.detach_request = detach_request

    def execute(self, value: object) -> dict[str, object]:
        return self.knot.require("execute")(value)

    def set_config(self, values: Mapping[str, object]) -> bool:
        return self.manager.require("set_config")(values)

    def create(self, value: object) -> dict[str, object]:
        request = self.create_request.require("execute")(value)
        return self.manager.require("create")(**request)

    def create_context(self, value: object) -> dict[str, object]:
        request = self.create_context_request.require("execute")(value)
        return self.manager.require("create_context")(**request)

    def assign(self, value: object) -> dict[str, object]:
        request = self.assign_request.require("execute")(value)
        return self.manager.require("assign")(**request)

    def rebind(self, value: object) -> dict[str, object]:
        request = self.rebind_request.require("execute")(value)
        return self.manager.require("rebind")(**request)

    def detach(self, value: object) -> dict[str, object]:
        request = self.detach_request.require("execute")(value)
        return self.manager.require("detach")(**request)
