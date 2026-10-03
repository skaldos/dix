from __future__ import annotations

import os
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Protocol

from roba import (
    RobaClient,
    daemon_status,
    parse_context_locator,
    parse_control_locator,
    resolve_daemon_locator,
)


class DaemonLoomStateError(RuntimeError):
    """Raised when a selected lifecycle edge is stale or state is ambiguous."""


class RobaLoomConnectionError(ValueError):
    """Raised when a value is not one of the explicit ROBA connection variants."""


class RobaLoomContextTargetError(ValueError):
    """Raised when a terminal ROBA Context target is invalid."""


class RobaLoomControlDiscoveryError(ValueError):
    """Raised when public Control metadata cannot form an exact Context target."""


class RobaLoomControlTargetError(ValueError):
    """Raised when a ROBA Control target marker or shape is invalid."""


class RobaLoomDelegationError(RuntimeError):
    """Raised when an owner-local Loom dependency violates its closed contract."""


class RobaLoomTargetDispatchError(ValueError):
    """Raised when a provider-local target cannot be dispatched exactly."""


class RobaLoomTargetError(ValueError):
    """Raised when a ROBA daemon target marker or shape is invalid."""


class Api(Protocol):
    def require(self, function_id: str) -> Callable[..., object]: ...


_CONFIG_FIELDS = ("daemon_id", "runtime_root", "logs_root", "timeout")
_BASIC_FIELDS = frozenset(_CONFIG_FIELDS)
_CAPABILITY_FIELDS = _BASIC_FIELDS | frozenset(
    {"pid", "daemon_socket", "control_socket", "control_token"}
)
_CAPABILITY_FIELD_ORDER = (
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
    """Expose one categorized sparse Connection, daemon and Control ROBA Loom."""

    def __init__(
        self,
        *,
        context: object,
        config: Mapping[str, object],
        capability_connection: Api,
        connection: Api,
        context_target: Api,
        control: Api,
        control_target: Api,
        daemon: Api,
        daemon_config: Api,
        daemon_status: Api,
        daemon_target: Api,
        loom: Api,
        object_reference: Api,
        operations: Api,
        roba_daemon: Api,
        routing: Api,
        target: Api,
    ) -> None:
        self.capability_connection = capability_connection
        self.connection = connection
        self.context_target = context_target
        self.control_target = control_target
        self.daemon_config = daemon_config
        self.daemon_status = daemon_status
        self.daemon_target = daemon_target
        self.loom = loom
        self.object_reference = object_reference
        self.operations = operations
        self.roba_daemon = roba_daemon
        self.routing = routing
        self.target = target

    def execute(
        self,
        value: object,
        object_id: str | None = None,
    ) -> list[dict[str, object]]:
        if object_id is None:
            config = self._request(value)
            return self._validated_references(self._loom(config))
        if object_id == "connection":
            connection = self.materialize_connection(value)
            references = self._validated_references(
                self._loom(connection, object_id)
            )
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
        if object_id == "daemon":
            daemon_target = self.materialize_daemon_target(value)
            references = self._validated_references(
                self._loom(daemon_target, object_id)
            )
            return [item for item in references if item["object_id"] == "connect"]
        if object_id == "control":
            control_target = self.materialize_control_target(value)
            return self._validated_references(
                self._loom(control_target, object_id)
            )
        if object_id == "connect":
            target = self._materialize_target(value)
            if target["target"] == "daemon":
                return self._daemon_offers(target)
            return self.discover_contexts(target)
        if object_id == "context":
            self.materialize_context_target(value)
            return []
        if object_id in {"start", "status", "stop"}:
            request = self._request(value)
            running = self._running(request)
            if object_id == "start" and running:
                raise DaemonLoomStateError(
                    "ROBA daemon start selection is stale: daemon is active"
                )
            if object_id in {"status", "stop"} and not running:
                raise DaemonLoomStateError(
                    f"ROBA daemon {object_id} selection is stale: daemon is stopped"
                )
            return self._validated_references(self._loom(request, object_id))
        if object_id == "daemon_status":
            self.materialize_status(value)
        return self._validated_references(self._loom(value, object_id))

    def handle_daemon(self, value: object) -> dict[str, object]:
        connection = self.materialize_connection(value)
        return self.materialize_daemon_target({**connection, "target": "daemon"})

    def handle_control(self, value: object) -> dict[str, object]:
        connection = self.materialize_connection(value)
        return self.materialize_control_target({**connection, "target": "control"})

    def handle_start(self, value: object) -> dict[str, object]:
        request = self._request(value)
        self._configure(request)
        creation = self.roba_daemon.require("start")()
        return {
            **request,
            "pid": _required_integer(getattr(creation, "pid", None), "pid"),
            "daemon_socket": str(
                _required_path(
                    getattr(creation, "daemon_socket", None), "daemon_socket"
                )
            ),
            "control_socket": str(
                _required_path(
                    getattr(creation, "control_socket", None), "control_socket"
                )
            ),
            "control_token": _required_creation_string(
                getattr(creation, "control_token", None), "control_token"
            ),
        }

    def handle_status(self, value: object) -> dict[str, object]:
        request = self._request(value)
        self._configure(request)
        status = self.roba_daemon.require("status")()
        if not isinstance(status, Mapping):
            raise TypeError("ROBA daemon status must return a mapping")
        return dict(status)

    def handle_stop(self, value: object) -> dict[str, object]:
        request = self._request(value)
        self._configure(request)
        stopped = self.roba_daemon.require("stop")()
        if not isinstance(stopped, Mapping):
            raise TypeError("ROBA daemon stop must return a mapping")
        return request

    def materialize_connection(self, value: object) -> dict[str, object]:
        if not isinstance(value, Mapping) or any(
            not isinstance(key, str) for key in value
        ):
            raise RobaLoomConnectionError(
                "ROBA connection must be a string-keyed mapping"
            )
        fields = frozenset(value)
        if fields == _BASIC_FIELDS:
            result = self.daemon_config.require("execute")(value)
        elif fields == _CAPABILITY_FIELDS:
            result = self.capability_connection.require("execute")(value)
        else:
            raise RobaLoomConnectionError(
                "ROBA connection fields must exactly match the basic or capability variant"
            )
        if not isinstance(result, dict):
            raise TypeError("ROBA connection Strand must return a dictionary")
        return result

    def materialize_daemon_target(self, value: object) -> dict[str, object]:
        materialized = self._object_strand(self.daemon_target, value, "daemon target")
        if materialized.get("target") != "daemon":
            raise RobaLoomTargetError("ROBA daemon target must be exactly 'daemon'")
        connection = self.materialize_connection(
            {key: item for key, item in materialized.items() if key != "target"}
        )
        return {**connection, "target": "daemon"}

    def materialize_control_target(self, value: object) -> dict[str, object]:
        materialized = self._object_strand(self.control_target, value, "Control target")
        if frozenset(materialized) != _CAPABILITY_FIELDS | {"target"}:
            raise RobaLoomControlTargetError(
                "ROBA Control target requires an exact capability connection"
            )
        if materialized["target"] != "control":
            raise RobaLoomControlTargetError(
                "ROBA Control target must be exactly 'control'"
            )
        connection = self.materialize_connection(
            {field: materialized[field] for field in _CAPABILITY_FIELD_ORDER}
        )
        if frozenset(connection) != _CAPABILITY_FIELDS:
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
            item = connection[field]
            if not isinstance(item, str) or not item:
                raise RobaLoomControlTargetError(
                    f"ROBA Control target field {field!r} must be a non-empty string"
                )
        parse_control_locator(f"unix:{connection['control_socket']}")
        return {**connection, "target": "control"}

    def materialize_context_target(self, value: object) -> dict[str, object]:
        materialized = self._object_strand(self.context_target, value, "Context target")
        if materialized["target"] != "context":
            raise RobaLoomContextTargetError(
                "ROBA Context target must be exactly 'context'"
            )
        connection = self.materialize_connection(
            {field: materialized[field] for field in _CAPABILITY_FIELD_ORDER}
        )
        if frozenset(connection) != _CAPABILITY_FIELDS:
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
        return {**materialized, "context_locator": str(locator)}

    def discover_contexts(self, value: object) -> list[dict[str, object]]:
        target = self.materialize_control_target(value)
        projected = [self._project_context(target, item) for item in self._contexts(target)]
        projected.sort(key=lambda item: item["context_id"])
        return [self._context_reference(item) for item in projected]

    def materialize_status(self, value: object) -> dict[str, object]:
        return self._object_strand(self.daemon_status, value, "daemon status")

    def _daemon_offers(self, target: Mapping[str, object]) -> list[dict[str, object]]:
        config = self._target_config(target)
        running = self._running(config)
        allowed = {"status", "stop"} if running else {"start"}
        references = self._validated_references(self._loom(dict(target), "daemon"))
        return [item for item in references if item["object_id"] in allowed]

    def _materialize_target(self, value: object) -> dict[str, object]:
        materialized = self._object_strand(self.target, value, "target")
        marker = materialized.get("target")
        if marker == "daemon":
            return self.materialize_daemon_target(materialized)
        if marker == "control":
            return self.materialize_control_target(materialized)
        raise RobaLoomTargetDispatchError("unsupported ROBA target marker")

    def _target_config(self, value: Mapping[str, object]) -> dict[str, object]:
        target = self.materialize_daemon_target(value)
        return self._request({field: target[field] for field in _CONFIG_FIELDS})

    def _request(self, value: object) -> dict[str, object]:
        return self._object_strand(
            self.daemon_config, value, "daemon configuration"
        )

    def _configure(self, request: Mapping[str, object]) -> None:
        changed = self.roba_daemon.require("set")(request)
        if type(changed) is not bool:
            raise TypeError("ROBA daemon set must return a boolean")

    def _contexts(self, target: Mapping[str, object]) -> list[dict[str, object]]:
        environment = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith("ROBA_")
        }
        environment["ROBA_RUNTIME_ROOT"] = _metadata_string(target, "runtime_root")
        environment["ROBA_LOGS_ROOT"] = _metadata_string(target, "logs_root")
        control_locator = parse_control_locator(
            f"unix:{_metadata_string(target, 'control_socket')}"
        )
        result = RobaClient(
            env=environment,
            timeout=_metadata_number(target, "timeout"),
        ).control(
            locator=str(control_locator),
            token=_metadata_string(target, "control_token"),
        ).contexts()
        if not isinstance(result, list) or any(
            not isinstance(item, dict) for item in result
        ):
            raise RobaLoomControlDiscoveryError(
                "ROBA Control discovery must return Context metadata mappings"
            )
        return result

    def _project_context(
        self,
        target: Mapping[str, object],
        metadata: Mapping[str, object],
    ) -> dict[str, object]:
        context_id = _metadata_string(metadata, "id")
        socket = _metadata_string(metadata, "socket")
        locator = parse_context_locator(f"unix:{socket}")
        if locator.scheme != "unix":
            raise RobaLoomControlDiscoveryError(
                "ROBA Control metadata must contain a direct Context socket"
            )
        return self.materialize_context_target(
            {
                **{field: target[field] for field in _CAPABILITY_FIELD_ORDER},
                "target": "context",
                "context_id": context_id,
                "context_name": _metadata_string(metadata, "name"),
                "context_locator": str(locator),
                "context_created_at": _metadata_string(metadata, "created_at"),
                "context_updated_at": _metadata_string(metadata, "updated_at"),
            }
        )

    def _context_reference(self, value: Mapping[str, object]) -> dict[str, object]:
        context_id = _metadata_string(value, "context_id")
        return self._reference(
            "context",
            f"Use ROBA context {context_id}.",
            dict(value),
        )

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

    def _object_strand(
        self,
        strand: Api,
        value: object,
        label: str,
    ) -> dict[str, object]:
        result = strand.require("execute")(value)
        if not isinstance(result, dict):
            raise TypeError(f"ROBA {label} Strand must return a dictionary")
        return result

    def _loom(
        self,
        value: object,
        object_id: str | None = None,
    ) -> list[dict[str, object]]:
        return _references(self.loom.require("execute")(value, object_id))

    def _validated_references(
        self,
        references: list[dict[str, object]],
    ) -> list[dict[str, object]]:
        validators: dict[str, Callable[[object], object]] = {
            "connection": self.materialize_connection,
            "daemon": self.materialize_daemon_target,
            "control": self.materialize_control_target,
            "connect": self._materialize_target,
            "context": self.materialize_context_target,
            "start": self._request,
            "status": self._request,
            "stop": self._request,
            "daemon_status": self.materialize_status,
        }
        for reference in references:
            validator = validators.get(str(reference["object_id"]))
            if validator is not None:
                validator(reference["value"])
        return references

    @staticmethod
    def _running(request: Mapping[str, object]) -> bool:
        daemon_id = _config_string(request, "daemon_id")
        environment = _environment(request)
        endpoint = resolve_daemon_locator(f"id:{daemon_id}", env=environment).socket
        runtime_directory = endpoint.parent
        if not runtime_directory.exists():
            return False
        if not endpoint.exists():
            raise DaemonLoomStateError(
                f"ROBA daemon runtime exists without daemon endpoint: {runtime_directory}"
            )
        status = daemon_status(daemon=f"id:{daemon_id}", env=environment)
        if status.get("daemon_id") != daemon_id:
            raise DaemonLoomStateError(
                "ROBA daemon endpoint reported a different daemon_id"
            )
        return True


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


def _environment(request: Mapping[str, object]) -> dict[str, str]:
    environment = {
        key: value for key, value in os.environ.items() if not key.startswith("ROBA_")
    }
    environment["ROBA_RUNTIME_ROOT"] = _config_string(request, "runtime_root")
    environment["ROBA_LOGS_ROOT"] = _config_string(request, "logs_root")
    return environment


def _config_string(request: Mapping[str, object], name: str) -> str:
    value = request.get(name)
    if not isinstance(value, str) or not value:
        raise TypeError(
            f"ROBA daemon configuration {name} must be a non-empty string"
        )
    return value


def _metadata_string(values: Mapping[str, object], name: str) -> str:
    value = values.get(name)
    if not isinstance(value, str) or not value:
        raise RobaLoomControlDiscoveryError(
            f"ROBA Control metadata field {name!r} must be a non-empty string"
        )
    return value


def _metadata_number(values: Mapping[str, object], name: str) -> float:
    value = values.get(name)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise RobaLoomControlDiscoveryError(
            f"ROBA Control target field {name!r} must be a number"
        )
    return float(value)


def _required_creation_string(value: object, label: str) -> str:
    if not isinstance(value, str) or not value:
        raise TypeError(f"ROBA daemon creation {label} must be a non-empty string")
    return value


def _required_integer(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"ROBA daemon creation {label} must be an integer")
    return value


def _required_path(value: object, label: str) -> Path:
    if not isinstance(value, Path):
        raise TypeError(f"ROBA daemon creation {label} must be a path")
    return value
