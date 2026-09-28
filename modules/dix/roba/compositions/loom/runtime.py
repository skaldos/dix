from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Protocol


class RobaLoomDelegationError(RuntimeError):
    """Raised when the delegated daemon Loom violates its closed reference contract."""


class Api(Protocol):
    def require(self, function_id: str) -> Callable[..., object]: ...


_CONFIG_FIELDS = ("daemon_id", "runtime_root", "logs_root", "timeout")


class Runtime:
    """Expose the sparse Connection -> target -> connect ROBA Loom."""

    def __init__(
        self,
        *,
        context: object,
        config: Mapping[str, object],
        connection: Api,
        context_target: Api,
        control_discovery: Api,
        control_target: Api,
        daemon_config: Api,
        daemon_loom: Api,
        daemon_target: Api,
        loom: Api,
        object_reference: Api,
        routing: Api,
        target: Api,
    ) -> None:
        self.connection = connection
        self.context_target = context_target
        self.control_discovery = control_discovery
        self.control_target = control_target
        self.daemon_config = daemon_config
        self.daemon_loom = daemon_loom
        self.daemon_target = daemon_target
        self.loom = loom
        self.object_reference = object_reference
        self.routing = routing
        self.target = target

    def execute(
        self,
        value: object,
        object_id: str | None = None,
    ) -> list[dict[str, object]]:
        if object_id is None:
            config = self._config(value)
            return self._loom(config)
        if object_id == "connection":
            connection = self.connection.require("execute")(value)
            if not isinstance(connection, dict):
                raise TypeError("ROBA connection must return a dictionary")
            references = self._loom(connection, object_id)
            if "control_token" in connection:
                routed = self.routing.require("execute")({"control": connection})
                if not isinstance(routed, Mapping) or set(routed) != {"control"}:
                    raise RobaLoomDelegationError(
                        "ROBA Loom routing must return exactly one control target"
                    )
                references.append(
                    self._reference(
                        "control",
                        "Use the ROBA Control authority carried by this connection.",
                        routed["control"],
                    )
                )
            return references
        if object_id == "connect":
            target = self._target(value)
            if target["target"] == "daemon":
                config = self._target_config(target)
                return self._delegated(config, "daemon")
            return _references(self.control_discovery.require("execute")(target))
        if object_id == "context":
            self.context_target.require("execute")(value)
            return []
        if object_id in {"start", "status", "stop"}:
            config = self._config(value)
            references = self._delegated(config, object_id)
            if object_id == "status":
                _one(references, "daemon_status")
                return references
            expected = "connection" if object_id == "start" else "daemon"
            selected = _one(references, expected)
            if object_id == "start":
                connection = self.connection.require("execute")(selected["value"])
                return self._loom(connection)
            stopped = self._config(selected["value"])
            return self._loom(stopped)
        return self._loom(value, object_id)

    def _target_config(self, value: object) -> dict[str, object]:
        target = self.daemon_target.require("execute")(value)
        if not isinstance(target, Mapping):
            raise TypeError("ROBA daemon target must return a mapping")
        return self._config({field: target[field] for field in _CONFIG_FIELDS})

    def _target(self, value: object) -> dict[str, object]:
        result = self.target.require("execute")(value)
        if not isinstance(result, dict):
            raise TypeError("ROBA target must return a dictionary")
        return result

    def _config(self, value: object) -> dict[str, object]:
        result = self.daemon_config.require("execute")(value)
        if not isinstance(result, dict):
            raise TypeError("ROBA daemon configuration must return a dictionary")
        return result

    def _loom(self, value: object, object_id: str | None = None) -> list[dict[str, object]]:
        return _references(self.loom.require("execute")(value, object_id))

    def _delegated(self, value: object, object_id: str) -> list[dict[str, object]]:
        return _references(self.daemon_loom.require("execute")(value, object_id))

    def _reference(
        self,
        object_id: str,
        description: str,
        value: object,
    ) -> dict[str, object]:
        result = self.object_reference.require("execute")(
            {
                "object_id": object_id,
                "description": description,
                "value": value,
            }
        )
        if not isinstance(result, dict) or set(result) != {
            "object_id",
            "description",
            "value",
        }:
            raise RobaLoomDelegationError(
                "ROBA Loom object reference must be a closed mapping"
            )
        return result


def _references(value: object) -> list[dict[str, object]]:
    if not isinstance(value, list) or any(
        not isinstance(item, dict)
        or set(item) != {"object_id", "description", "value"}
        for item in value
    ):
        raise RobaLoomDelegationError(
            "ROBA Loom dependency must return closed object references"
        )
    return value


def _one(references: list[dict[str, object]], object_id: str) -> dict[str, object]:
    matches = [item for item in references if item["object_id"] == object_id]
    if len(matches) != 1 or len(references) != 1:
        raise RobaLoomDelegationError(
            f"ROBA daemon Loom must return exactly one {object_id!r} reference"
        )
    return matches[0]
