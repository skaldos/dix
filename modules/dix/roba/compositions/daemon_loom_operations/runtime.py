from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Protocol


class Api(Protocol):
    def require(self, function_id: str) -> Callable[..., object]: ...


class Runtime:
    """Bind strict daemon requests to the existing native lifecycle composition."""

    def __init__(
        self,
        *,
        context: object,
        config: Mapping[str, object],
        daemon_config: Api,
        knot: Api,
        roba_daemon: Api,
    ) -> None:
        self.daemon_config = daemon_config
        self.knot = knot
        self.roba_daemon = roba_daemon

    def execute(self, value: object) -> dict[str, object]:
        result = self.knot.require("execute")(value)
        if not isinstance(result, dict):
            raise TypeError("daemon operations Knot must return a dictionary")
        return result

    def handle_start(self, value: object) -> dict[str, object]:
        request = self._request(value)
        self._configure(request)
        creation = self.roba_daemon.require("start")()
        return {
            **request,
            "pid": _required_integer(getattr(creation, "pid", None), "pid"),
            "daemon_socket": str(_required_path(getattr(creation, "daemon_socket", None),
                                                "daemon_socket")),
            "control_socket": str(_required_path(getattr(creation, "control_socket", None),
                                                 "control_socket")),
            "control_token": _required_string(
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

    def _request(self, value: object) -> dict[str, object]:
        request = self.daemon_config.require("execute")(value)
        if not isinstance(request, dict):
            raise TypeError("daemon configuration Strand must return a dictionary")
        return request

    def _configure(self, request: Mapping[str, object]) -> None:
        changed = self.roba_daemon.require("set")(request)
        if type(changed) is not bool:
            raise TypeError("ROBA daemon set must return a boolean")


def _required_string(value: object, label: str) -> str:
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
