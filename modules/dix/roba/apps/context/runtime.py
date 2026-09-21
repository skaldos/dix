from __future__ import annotations

import os
from collections.abc import Callable, Mapping
from typing import Protocol

from dix.core.application import ApplicationRuntimeContext

_DEFAULT_RUNTIME_ROOT = os.environ.get("DIX_ROBA_RUNTIME_ROOT", "~/.roba/runtime")
_DEFAULT_LOGS_ROOT = os.environ.get("DIX_ROBA_LOGS_ROOT", "~/.roba/logs")


class ContextApi(Protocol):
    def require(self, function_id: str) -> Callable[..., object]: ...


class Runtime:
    """Expose Context creation and registry lookup with explicit daemon configuration."""

    def __init__(self, *, context: ApplicationRuntimeContext,
                 config: Mapping[str, object], operations: ContextApi) -> None:
        self.context = context
        self.config = config
        self.operations = operations

    def create(self, *, context_id: str, name: str = "",
               daemon_id: str = "default", runtime_root: str = _DEFAULT_RUNTIME_ROOT,
               logs_root: str = _DEFAULT_LOGS_ROOT, timeout: float = 5.0) -> dict[str, object]:
        result = self._invoke("create", daemon_id, runtime_root, logs_root, timeout,
                              context_id=context_id, name=name)
        if not isinstance(result, dict):
            raise TypeError("created Context must return a dictionary")
        return result

    def list(self, *, daemon_id: str = "default", runtime_root: str = _DEFAULT_RUNTIME_ROOT,
             logs_root: str = _DEFAULT_LOGS_ROOT, timeout: float = 5.0) -> list[dict[str, object]]:
        result = self._invoke("list", daemon_id, runtime_root, logs_root, timeout)
        if not isinstance(result, list):
            raise TypeError("Context list must return a list")
        return result

    def credentials(self, *, context_id: str, daemon_id: str = "default",
                    runtime_root: str = _DEFAULT_RUNTIME_ROOT,
                    logs_root: str = _DEFAULT_LOGS_ROOT, timeout: float = 5.0) -> dict[str, object]:
        result = self._invoke("credentials", daemon_id, runtime_root, logs_root,
                              timeout, context_id=context_id)
        if not isinstance(result, dict):
            raise TypeError("Context credentials must return a dictionary")
        return result

    def _invoke(self, action: str, daemon_id: str, runtime_root: str,
                logs_root: str, timeout: float, *, context_id: str = "",
                name: str = "") -> object:
        request: dict[str, object] = {
            "config": {
                "daemon_id": daemon_id,
                "runtime_root": runtime_root,
                "logs_root": logs_root,
                "timeout": timeout,
            },
        }
        if action != "list":
            request["context_id"] = context_id
        if action == "create":
            request["name"] = name
        result = self.operations.require("execute")({action: request})
        if not isinstance(result, Mapping) or action not in result:
            raise TypeError("Context operation must return the requested result")
        return result[action]
