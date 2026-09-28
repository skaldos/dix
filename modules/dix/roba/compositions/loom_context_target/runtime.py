from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Protocol

from roba import parse_context_locator


class RobaLoomContextTargetError(ValueError):
    """Raised when a terminal ROBA Context target is invalid."""


class Api(Protocol):
    def require(self, function_id: str) -> Callable[..., object]: ...


_CAPABILITY_FIELDS = (
    "daemon_id",
    "runtime_root",
    "logs_root",
    "timeout",
    "pid",
    "daemon_socket",
    "control_socket",
    "control_token",
)


class Runtime:
    """Validate one exact Context target and normalize its direct Unix locator."""

    def __init__(
        self,
        *,
        context: object,
        config: Mapping[str, object],
        connection: Api,
        strand: Api,
    ) -> None:
        self.connection = connection
        self.strand = strand

    def execute(self, value: object) -> dict[str, object]:
        process_input = self.strand.require("process_input")
        process_output = self.strand.require("process_output")
        materialized = process_output(process_input(value))
        if not isinstance(materialized, dict):
            raise TypeError("ROBA Context target Strand must return a dictionary")
        if materialized["target"] != "context":
            raise RobaLoomContextTargetError(
                "ROBA Context target must be exactly 'context'"
            )
        connection = self.connection.require("execute")(
            {field: materialized[field] for field in _CAPABILITY_FIELDS}
        )
        if not isinstance(connection, dict) or set(connection) != set(_CAPABILITY_FIELDS):
            raise RobaLoomContextTargetError(
                "ROBA Context target requires an exact capability connection"
            )
        for field in (
            "daemon_id",
            "runtime_root",
            "logs_root",
            "daemon_socket",
            "control_socket",
            "control_token",
            "context_id",
            "context_name",
            "context_locator",
            "context_created_at",
            "context_updated_at",
        ):
            item = materialized[field]
            if not isinstance(item, str) or not item:
                raise RobaLoomContextTargetError(
                    f"ROBA Context target field {field!r} must be a non-empty string"
                )
        locator = parse_context_locator(materialized["context_locator"])
        if locator.scheme != "unix":
            raise RobaLoomContextTargetError(
                "ROBA Context target requires a direct unix: locator"
            )
        return {
            **materialized,
            "context_locator": str(locator),
        }
