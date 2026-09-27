from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Protocol


class RobaLoomTargetError(ValueError):
    """Raised when a ROBA daemon target marker or shape is invalid."""


class Api(Protocol):
    def require(self, function_id: str) -> Callable[..., object]: ...


class Runtime:
    """Validate the local daemon marker around one exact sparse connection."""

    def __init__(
        self,
        *,
        context: object,
        config: Mapping[str, object],
        connection: Api,
    ) -> None:
        self.connection = connection

    def execute(self, value: object) -> dict[str, object]:
        if not isinstance(value, Mapping) or any(not isinstance(key, str) for key in value):
            raise RobaLoomTargetError("ROBA daemon target must be a string-keyed mapping")
        if value.get("target") != "daemon":
            raise RobaLoomTargetError("ROBA daemon target must be exactly 'daemon'")
        connection = {key: item for key, item in value.items() if key != "target"}
        materialized = self.connection.require("execute")(connection)
        if not isinstance(materialized, dict):
            raise TypeError("ROBA connection must return a dictionary")
        return {**materialized, "target": "daemon"}
