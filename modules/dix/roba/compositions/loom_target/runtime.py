from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Protocol


class RobaLoomTargetDispatchError(ValueError):
    """Raised when a provider-local target cannot be dispatched exactly."""


class Api(Protocol):
    def require(self, function_id: str) -> Callable[..., object]: ...


class Runtime:
    """Dispatch only the exact Daemon and Control targets accepted by Connect."""

    def __init__(
        self,
        *,
        context: object,
        config: Mapping[str, object],
        control: Api,
        daemon: Api,
    ) -> None:
        self.control = control
        self.daemon = daemon

    def execute(self, value: object) -> dict[str, object]:
        if not isinstance(value, Mapping):
            raise RobaLoomTargetDispatchError("ROBA target must be a mapping")
        marker = value.get("target")
        if marker == "daemon":
            result = self.daemon.require("execute")(value)
        elif marker == "control":
            result = self.control.require("execute")(value)
        else:
            raise RobaLoomTargetDispatchError("unsupported ROBA target marker")
        if not isinstance(result, dict):
            raise TypeError("ROBA target must return a dictionary")
        return result
