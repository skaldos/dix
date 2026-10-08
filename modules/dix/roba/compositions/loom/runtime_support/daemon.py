from __future__ import annotations

from collections.abc import Mapping

from roba import daemon_status, resolve_daemon_locator

from .connection import _CONFIG_FIELDS
from .shared import (
    DaemonLoomStateError,
    RobaLoomTargetError,
    _config_string,
    _environment,
    _required_creation_string,
    _required_integer,
    _required_path,
)


def handle_daemon(runtime, value: object) -> dict[str, object]:
    connection = runtime.materialize_connection(value)
    if runtime._connection_kind(connection) not in {"basic", "capability"}:
        raise RobaLoomTargetError(
            "ROBA daemon target requires a daemon connection"
        )
    return runtime.materialize_daemon_target({**connection, "target": "daemon"})


def handle_start(runtime, value: object) -> dict[str, object]:
    request = runtime._request(value)
    runtime._configure(request)
    creation = runtime.roba_daemon.require("start")()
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


def handle_status(runtime, value: object) -> dict[str, object]:
    request = runtime._request(value)
    runtime._configure(request)
    status = runtime.roba_daemon.require("status")()
    if not isinstance(status, Mapping):
        raise TypeError("ROBA daemon status must return a mapping")
    return dict(status)


def handle_stop(runtime, value: object) -> dict[str, object]:
    request = runtime._request(value)
    runtime._configure(request)
    stopped = runtime.roba_daemon.require("stop")()
    if not isinstance(stopped, Mapping):
        raise TypeError("ROBA daemon stop must return a mapping")
    return request


def materialize_daemon_target(runtime, value: object) -> dict[str, object]:
    materialized = runtime._object_strand(runtime.daemon_target, value, "daemon target")
    if materialized.get("target") != "daemon":
        raise RobaLoomTargetError("ROBA daemon target must be exactly 'daemon'")
    connection = runtime.materialize_connection(
        {key: item for key, item in materialized.items() if key != "target"}
    )
    if runtime._connection_kind(connection) not in {"basic", "capability"}:
        raise RobaLoomTargetError(
            "ROBA daemon target requires a daemon connection"
        )
    return {**connection, "target": "daemon"}


def materialize_status(runtime, value: object) -> dict[str, object]:
    return runtime._object_strand(runtime.daemon_status, value, "daemon status")


def _daemon_offers(runtime, target: Mapping[str, object]) -> list[dict[str, object]]:
    config = runtime._target_config(target)
    running = runtime._running(config)
    allowed = {"status", "stop"} if running else {"start"}
    references = runtime._validated_references(runtime._loom(dict(target), "daemon"))
    return [item for item in references if item["object_id"] in allowed]


def _target_config(runtime, value: Mapping[str, object]) -> dict[str, object]:
    target = runtime.materialize_daemon_target(value)
    return runtime._request({field: target[field] for field in _CONFIG_FIELDS})


def _request(runtime, value: object) -> dict[str, object]:
    return runtime._object_strand(
        runtime.daemon_config, value, "daemon configuration"
    )


def _configure(runtime, request: Mapping[str, object]) -> None:
    changed = runtime.roba_daemon.require("set")(request)
    if type(changed) is not bool:
        raise TypeError("ROBA daemon set must return a boolean")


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
