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
                 config: Mapping[str, object], roba_context: ContextApi) -> None:
        self.context = context
        self.config = config
        self.roba_context = roba_context

    def create(self, *, context_id: str, name: str = "",
               daemon_id: str = "default", runtime_root: str = _DEFAULT_RUNTIME_ROOT,
               logs_root: str = _DEFAULT_LOGS_ROOT, timeout: float = 5.0) -> dict[str, object]:
        self._configure(daemon_id, runtime_root, logs_root, timeout)
        result = self.roba_context.require("create")(context_id, name)
        if not isinstance(result, dict):
            raise TypeError("created Context must return a dictionary")
        return result

    def list(self, *, daemon_id: str = "default", runtime_root: str = _DEFAULT_RUNTIME_ROOT,
             logs_root: str = _DEFAULT_LOGS_ROOT, timeout: float = 5.0) -> list[dict[str, object]]:
        self._configure(daemon_id, runtime_root, logs_root, timeout)
        result = self.roba_context.require("list")()
        if not isinstance(result, list):
            raise TypeError("Context list must return a list")
        return result

    def credentials(self, *, context_id: str, daemon_id: str = "default",
                    runtime_root: str = _DEFAULT_RUNTIME_ROOT,
                    logs_root: str = _DEFAULT_LOGS_ROOT, timeout: float = 5.0) -> dict[str, object]:
        self._configure(daemon_id, runtime_root, logs_root, timeout)
        result = self.roba_context.require("credentials")(context_id)
        if not isinstance(result, dict):
            raise TypeError("Context credentials must return a dictionary")
        return result

    def _configure(self, daemon_id: str, runtime_root: str, logs_root: str,
                   timeout: float) -> None:
        changed = self.roba_context.require("set_config")({
            "daemon_id": daemon_id,
            "runtime_root": runtime_root,
            "logs_root": logs_root,
            "timeout": timeout,
        })
        if type(changed) is not bool:
            raise TypeError("Context config set must return a boolean")
