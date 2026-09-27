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
        daemon: Api,
        target: Api,
        knot: Api,
    ) -> None:
        self.target = target
        self.knot = knot

    def execute(self, value: object) -> dict[str, object]:
        result = self.knot.require("execute")(value)
        if not isinstance(result, dict):
            raise TypeError("ROBA Loom routing Knot must return a dictionary")
        return result

    def handle_daemon(self, value: object) -> dict[str, object]:
        if not isinstance(value, Mapping):
            raise TypeError("ROBA connection route must receive a mapping")
        result = self.target.require("execute")({**value, "target": "daemon"})
        if not isinstance(result, dict):
            raise TypeError("ROBA daemon target must return a dictionary")
        return result
