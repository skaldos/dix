from __future__ import annotations

import os
from collections.abc import Callable, Mapping
from typing import Protocol

from roba import RobaClient, parse_context_locator, parse_control_locator


class RobaLoomControlDiscoveryError(ValueError):
    """Raised when public Control metadata cannot form an exact Context target."""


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
    """Resolve one explicit Control capability into closed terminal Context references."""

    def __init__(
        self,
        *,
        context: object,
        config: Mapping[str, object],
        context_target: Api,
        control_target: Api,
        object_reference: Api,
    ) -> None:
        self.context_target = context_target
        self.control_target = control_target
        self.object_reference = object_reference

    def execute(self, value: object) -> list[dict[str, object]]:
        target = self.control_target.require("execute")(value)
        if not isinstance(target, dict):
            raise TypeError("ROBA Control target must return a dictionary")
        projected = [self._project(target, item) for item in self._contexts(target)]
        projected.sort(key=lambda item: item["context_id"])
        return [self._reference(item) for item in projected]

    def _contexts(self, target: Mapping[str, object]) -> list[dict[str, object]]:
        environment = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith("ROBA_")
        }
        environment["ROBA_RUNTIME_ROOT"] = _required_string(target, "runtime_root")
        environment["ROBA_LOGS_ROOT"] = _required_string(target, "logs_root")
        control_locator = parse_control_locator(
            f"unix:{_required_string(target, 'control_socket')}"
        )
        timeout = _required_number(target, "timeout")
        token = _required_string(target, "control_token")
        result = RobaClient(env=environment, timeout=timeout).control(
            locator=str(control_locator),
            token=token,
        ).contexts()
        if not isinstance(result, list) or any(not isinstance(item, dict) for item in result):
            raise RobaLoomControlDiscoveryError(
                "ROBA Control discovery must return Context metadata mappings"
            )
        return result

    def _project(
        self,
        target: Mapping[str, object],
        metadata: Mapping[str, object],
    ) -> dict[str, object]:
        context_id = _required_string(metadata, "id")
        socket = _required_string(metadata, "socket")
        locator = parse_context_locator(f"unix:{socket}")
        if locator.scheme != "unix":
            raise RobaLoomControlDiscoveryError(
                "ROBA Control metadata must contain a direct Context socket"
            )
        value = {
            **{field: target[field] for field in _CAPABILITY_FIELDS},
            "target": "context",
            "context_id": context_id,
            "context_name": _required_string(metadata, "name"),
            "context_locator": str(locator),
            "context_created_at": _required_string(metadata, "created_at"),
            "context_updated_at": _required_string(metadata, "updated_at"),
        }
        result = self.context_target.require("execute")(value)
        if not isinstance(result, dict):
            raise TypeError("ROBA Context target must return a dictionary")
        return result

    def _reference(self, value: Mapping[str, object]) -> dict[str, object]:
        context_id = _required_string(value, "context_id")
        result = self.object_reference.require("execute")(
            {
                "object_id": "context",
                "description": f"Use ROBA context {context_id}.",
                "value": dict(value),
            }
        )
        if not isinstance(result, dict) or set(result) != {
            "object_id",
            "description",
            "value",
        }:
            raise RobaLoomControlDiscoveryError(
                "ROBA Control discovery must return closed object references"
            )
        return result


def _required_string(values: Mapping[str, object], name: str) -> str:
    value = values.get(name)
    if not isinstance(value, str) or not value:
        raise RobaLoomControlDiscoveryError(
            f"ROBA Control metadata field {name!r} must be a non-empty string"
        )
    return value


def _required_number(values: Mapping[str, object], name: str) -> float:
    value = values.get(name)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise RobaLoomControlDiscoveryError(
            f"ROBA Control target field {name!r} must be a number"
        )
    return float(value)
