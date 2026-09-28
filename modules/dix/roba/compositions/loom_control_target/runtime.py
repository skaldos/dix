from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Protocol

from roba import parse_control_locator


class RobaLoomControlTargetError(ValueError):
    """Raised when a ROBA Control target marker or shape is invalid."""


class Api(Protocol):
    def require(self, function_id: str) -> Callable[..., object]: ...


_CAPABILITY_FIELDS = frozenset(
    {
        "daemon_id",
        "runtime_root",
        "logs_root",
        "timeout",
        "pid",
        "daemon_socket",
        "control_socket",
        "control_token",
    }
)


class Runtime:
    """Validate the local Control marker around one exact capability connection."""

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
            raise RobaLoomControlTargetError(
                "ROBA Control target must be a string-keyed mapping"
            )
        if value.get("target") != "control":
            raise RobaLoomControlTargetError("ROBA Control target must be exactly 'control'")
        connection = {key: item for key, item in value.items() if key != "target"}
        materialized = self.connection.require("execute")(connection)
        if not isinstance(materialized, dict):
            raise TypeError("ROBA connection must return a dictionary")
        if frozenset(materialized) != _CAPABILITY_FIELDS:
            raise RobaLoomControlTargetError(
                "ROBA Control target requires an exact capability connection"
            )
        for field in (
            "daemon_id",
            "runtime_root",
            "logs_root",
            "daemon_socket",
            "control_socket",
            "control_token",
        ):
            item = materialized[field]
            if not isinstance(item, str) or not item:
                raise RobaLoomControlTargetError(
                    f"ROBA Control target field {field!r} must be a non-empty string"
                )
        parse_control_locator(f"unix:{materialized['control_socket']}")
        return {**materialized, "target": "control"}
