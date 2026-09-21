from __future__ import annotations

import os
from collections.abc import Callable, Mapping
from typing import Protocol

from dix.core.application import ApplicationRuntimeContext

_DEFAULT_RUNTIME_ROOT = os.environ.get("DIX_ROBA_RUNTIME_ROOT", "~/.roba/runtime")
_DEFAULT_LOGS_ROOT = os.environ.get("DIX_ROBA_LOGS_ROOT", "~/.roba/logs")


class ControlApi(Protocol):
    def require(self, function_id: str) -> Callable[..., object]: ...


class Runtime:
    """Expose the control registry with explicit configuration per invocation."""

    def __init__(
        self,
        *,
        context: ApplicationRuntimeContext,
        config: Mapping[str, object],
        control: ControlApi,
    ) -> None:
        self.context = context
        self.config = config
        self.control = control

    def bootstrap(
        self,
        *,
        control_locator: str,
        control_token: str,
        daemon_id: str = "default",
        runtime_root: str = _DEFAULT_RUNTIME_ROOT,
        logs_root: str = _DEFAULT_LOGS_ROOT,
        timeout: float = 5.0,
    ) -> object:
        """Attach to a running ROBA daemon and create the DIX control registry."""
        self._set_config(daemon_id, runtime_root, logs_root, timeout)
        return self.control.require("bootstrap")(
            control_locator=control_locator,
            control_token=control_token,
        )

    def credentials(
        self,
        *,
        daemon_id: str = "default",
        runtime_root: str = _DEFAULT_RUNTIME_ROOT,
        logs_root: str = _DEFAULT_LOGS_ROOT,
        timeout: float = 5.0,
    ) -> dict[str, object]:
        """Read DIX control credentials through the root socket."""
        self._set_config(daemon_id, runtime_root, logs_root, timeout)
        value = self.control.require("credentials")()
        if not isinstance(value, dict):
            raise TypeError("control credentials must return a dictionary")
        return value

    def _set_config(
        self,
        daemon_id: str,
        runtime_root: str,
        logs_root: str,
        timeout: float,
    ) -> None:
        changed = self.control.require("set")(
            {
                "daemon_id": daemon_id,
                "runtime_root": runtime_root,
                "logs_root": logs_root,
                "timeout": timeout,
            }
        )
        if type(changed) is not bool:
            raise TypeError("ROBA control config set must return a boolean")
