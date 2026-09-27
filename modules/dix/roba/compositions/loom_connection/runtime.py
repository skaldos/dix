from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Protocol


class RobaLoomConnectionError(ValueError):
    """Raised when a value is not one of the two explicit ROBA connection variants."""


class Api(Protocol):
    def require(self, function_id: str) -> Callable[..., object]: ...


_BASIC_FIELDS = frozenset({"daemon_id", "runtime_root", "logs_root", "timeout"})
_CAPABILITY_FIELDS = _BASIC_FIELDS | frozenset(
    {"pid", "daemon_socket", "control_socket", "control_token"}
)


class Runtime:
    """Dispatch an explicitly addressed connection to one strict provider-local Strand."""

    def __init__(
        self,
        *,
        context: object,
        config: Mapping[str, object],
        basic: Api,
        capability: Api,
    ) -> None:
        self.basic = basic
        self.capability = capability

    def execute(self, value: object) -> dict[str, object]:
        if not isinstance(value, Mapping) or any(not isinstance(key, str) for key in value):
            raise RobaLoomConnectionError("ROBA connection must be a string-keyed mapping")
        fields = frozenset(value)
        if fields == _BASIC_FIELDS:
            result = self.basic.require("execute")(value)
        elif fields == _CAPABILITY_FIELDS:
            result = self.capability.require("execute")(value)
        else:
            raise RobaLoomConnectionError(
                "ROBA connection fields must exactly match the basic or capability variant"
            )
        if not isinstance(result, dict):
            raise TypeError("ROBA connection Strand must return a dictionary")
        return result
