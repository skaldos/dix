from __future__ import annotations

import json
import os
from collections.abc import Mapping
from pathlib import Path

_DEFAULT_RUNTIME_ROOT = os.environ.get("DIX_ROBA_RUNTIME_ROOT", "~/.roba/runtime")
_DEFAULT_LOGS_ROOT = os.environ.get("DIX_ROBA_LOGS_ROOT", "~/.roba/logs")


class Runtime:
    """A small typed CLI adapter; request files do not select executable code."""

    def __init__(
        self, *, context: object, config: Mapping[str, object], manager: object, management: object
    ) -> None:
        self.manager, self.management = manager, management

    def _configure(self, daemon_id, runtime_root, logs_root, timeout):
        values = {
            "daemon_id": daemon_id,
            "runtime_root": runtime_root,
            "logs_root": logs_root,
            "timeout": timeout,
        }
        self.manager.require("set_config")(values)
        self.management.require("set_config")(values)

    def apply(
        self,
        *,
        file: str,
        daemon_id: str = "default",
        runtime_root: str = _DEFAULT_RUNTIME_ROOT,
        logs_root: str = _DEFAULT_LOGS_ROOT,
        timeout: float = 5.0,
    ) -> object:
        # Parse before any network action. Keep decoding failures free of payload excerpts.
        try:
            value = json.loads(Path(file).expanduser().read_text(encoding="utf-8"))
        except (UnicodeError, json.JSONDecodeError):
            raise ValueError("invalid Manager request JSON file") from None
        self._configure(daemon_id, runtime_root, logs_root, timeout)
        return self.management.require("execute")(value)

    def list(
        self,
        *,
        manager_id: str = "",
        daemon_id: str = "default",
        runtime_root: str = _DEFAULT_RUNTIME_ROOT,
        logs_root: str = _DEFAULT_LOGS_ROOT,
        timeout: float = 5.0,
    ) -> object:
        self._configure(daemon_id, runtime_root, logs_root, timeout)
        return self.manager.require("list")(manager_id)

    def get(
        self,
        *,
        assignment_id: str,
        daemon_id: str = "default",
        runtime_root: str = _DEFAULT_RUNTIME_ROOT,
        logs_root: str = _DEFAULT_LOGS_ROOT,
        timeout: float = 5.0,
    ) -> object:
        self._configure(daemon_id, runtime_root, logs_root, timeout)
        return self.manager.require("get")(assignment_id)

    def credentials(
        self,
        *,
        assignment_id: str,
        daemon_id: str = "default",
        runtime_root: str = _DEFAULT_RUNTIME_ROOT,
        logs_root: str = _DEFAULT_LOGS_ROOT,
        timeout: float = 5.0,
    ) -> object:
        self._configure(daemon_id, runtime_root, logs_root, timeout)
        return self.manager.require("credentials")(assignment_id)
