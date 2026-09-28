from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Protocol


class Api(Protocol):
    def require(self, function_id: str) -> Callable[..., object]: ...


class Runtime:
    """Bind sparse ROBA routing to the existing owner-local Knot contract."""

    def __init__(
        self,
        *,
        context: object,
        config: Mapping[str, object],
        control: Api,
        control_target: Api,
        daemon: Api,
        daemon_target: Api,
        knot: Api,
    ) -> None:
        self.control_target = control_target
        self.daemon_target = daemon_target
        self.knot = knot

    def execute(self, value: object) -> dict[str, object]:
        result = self.knot.require("execute")(value)
        if not isinstance(result, dict):
            raise TypeError("ROBA Loom routing Knot must return a dictionary")
        return result

    def handle_daemon(self, value: object) -> dict[str, object]:
        if not isinstance(value, Mapping):
            raise TypeError("ROBA connection route must receive a mapping")
        result = self.daemon_target.require("execute")({**value, "target": "daemon"})
        if not isinstance(result, dict):
            raise TypeError("ROBA daemon target must return a dictionary")
        return result

    def handle_control(self, value: object) -> dict[str, object]:
        if not isinstance(value, Mapping):
            raise TypeError("ROBA connection route must receive a mapping")
        result = self.control_target.require("execute")({**value, "target": "control"})
        if not isinstance(result, dict):
            raise TypeError("ROBA Control target must return a dictionary")
        return result
