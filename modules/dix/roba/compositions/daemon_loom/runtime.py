from __future__ import annotations

import os
from collections.abc import Callable, Mapping
from typing import Protocol

from roba import daemon_status, resolve_daemon_locator


class DaemonLoomStateError(RuntimeError):
    """Raised when a selected lifecycle edge is stale or state is ambiguous."""


class Api(Protocol):
    def require(self, function_id: str) -> Callable[..., object]: ...


class Runtime:
    """Restrict a static Loom to the current native daemon lifecycle state."""

    def __init__(
        self,
        *,
        context: object,
        config: Mapping[str, object],
        connection: Api,
        daemon_config: Api,
        daemon_status: Api,
        loom: Api,
        operations: Api,
    ) -> None:
        self.daemon_config = daemon_config
        self.loom = loom

    def execute(
        self,
        value: object,
        object_id: str | None = None,
    ) -> list[dict[str, object]]:
        execute = self.loom.require("execute")
        if object_id in {"daemon", "start", "status", "stop"}:
            request = self._request(value)
            running = self._running(request)
            if object_id == "start" and running:
                raise DaemonLoomStateError("ROBA daemon start selection is stale: daemon is active")
            if object_id in {"status", "stop"} and not running:
                raise DaemonLoomStateError(
                    f"ROBA daemon {object_id} selection is stale: daemon is stopped"
                )
            references = execute(request, object_id)
            if object_id == "daemon":
                allowed = {"status", "stop"} if running else {"start"}
                return [item for item in _references(references) if item["object_id"] in allowed]
            return _references(references)
        return _references(execute(value, object_id))

    def _request(self, value: object) -> dict[str, object]:
        result = self.daemon_config.require("execute")(value)
        if not isinstance(result, dict):
            raise TypeError("daemon configuration Strand must return a dictionary")
        return result

    @staticmethod
    def _running(request: Mapping[str, object]) -> bool:
        daemon_id = _required_string(request, "daemon_id")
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
            raise DaemonLoomStateError("ROBA daemon endpoint reported a different daemon_id")
        return True


def _references(value: object) -> list[dict[str, object]]:
    if not isinstance(value, list) or any(not isinstance(item, dict) for item in value):
        raise TypeError("Loom execute must return a list of references")
    return value


def _environment(request: Mapping[str, object]) -> dict[str, str]:
    environment = {key: value for key, value in os.environ.items() if not key.startswith("ROBA_")}
    environment["ROBA_RUNTIME_ROOT"] = _required_string(request, "runtime_root")
    environment["ROBA_LOGS_ROOT"] = _required_string(request, "logs_root")
    return environment


def _required_string(request: Mapping[str, object], name: str) -> str:
    value = request.get(name)
    if not isinstance(value, str) or not value:
        raise TypeError(f"ROBA daemon configuration {name} must be a non-empty string")
    return value
