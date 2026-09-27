from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Protocol


class Api(Protocol):
    def require(self, function_id: str) -> Callable[..., object]: ...


class Runtime:
    """Expose the sparse Connection -> target -> connect ROBA Loom."""

    def __init__(
        self,
        *,
        context: object,
        config: Mapping[str, object],
        connection: Api,
        daemon_config: Api,
        daemon_target: Api,
        loom: Api,
        routing: Api,
    ) -> None:
        self.daemon_config = daemon_config
        self.loom = loom

    def execute(
        self,
        value: object,
        object_id: str | None = None,
    ) -> list[dict[str, object]]:
        execute = self.loom.require("execute")
        if object_id is None:
            value = self.daemon_config.require("execute")(value)
        result = execute(value, object_id)
        if not isinstance(result, list) or any(not isinstance(item, dict) for item in result):
            raise TypeError("ROBA Loom must return a list of object references")
        return result
