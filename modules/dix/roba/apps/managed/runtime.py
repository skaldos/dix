from __future__ import annotations

import os
from collections.abc import Mapping

from roba.identifiers import validate_identifier

from dix.core.application import ApplicationApi, ApplicationRuntimeContext

_DEFAULT_RUNTIME_ROOT = os.environ.get("DIX_ROBA_RUNTIME_ROOT", "~/.roba/runtime")
_DEFAULT_LOGS_ROOT = os.environ.get("DIX_ROBA_LOGS_ROOT", "~/.roba/logs")


class Runtime:
    """Compose raw ROBA start and DIX control attach with local ownership."""

    def __init__(
        self,
        *,
        context: ApplicationRuntimeContext,
        config: Mapping[str, object],
        daemon: ApplicationApi,
        control: ApplicationApi,
        manager: object,
    ) -> None:
        self.context = context
        self.config = config
        self.daemon = daemon
        self.control = control
        self.manager = manager

    def start(
        self,
        *,
        context_id: str = "",
        manager_id: str = "",
        daemon_id: str = "default",
        runtime_root: str = _DEFAULT_RUNTIME_ROOT,
        logs_root: str = _DEFAULT_LOGS_ROOT,
        timeout: float = 5.0,
    ) -> dict[str, object]:
        """Start one DIX-owned daemon and attach its control registry."""
        for label, value in (("context id", context_id), ("manager id", manager_id)):
            if not isinstance(value, str):
                raise TypeError(f"{label} must be a string")
            if value:
                validate_identifier(value, label=label)
        if context_id and context_id == manager_id:
            raise ValueError("Context and Manager IDs must differ")
        invocation = {
            "daemon_id": daemon_id,
            "runtime_root": runtime_root,
            "logs_root": logs_root,
            "timeout": timeout,
        }
        started = False
        try:
            creation = self.daemon.require("start")(**invocation)
            started = True
            control_locator = _required_locator(
                getattr(creation, "control_locator", None),
                "control_locator",
            )
            control_token = _required_string(
                getattr(creation, "control_token", None),
                "control_token",
            )
            result = self.control.require("bootstrap")(
                control_locator=control_locator,
                control_token=control_token,
                **invocation,
            )
            if not isinstance(result, dict):
                raise TypeError("ROBA control bootstrap must return a dictionary")
            if manager_id:
                self.manager.require("set_config")(invocation)
                result["manager"] = self.manager.require("create")(manager_id)
            if context_id:
                if manager_id:
                    result["assignment"] = self.manager.require("create_context")(
                        manager_id, context_id
                    )
                else:
                    result["context"] = self.control.require("create_context")(
                        context_id=context_id, **invocation
                    )
            return result
        except Exception as error:
            if not started:
                raise
            cleanup_errors: list[str] = []
            try:
                self.daemon.require("stop")(**invocation)
            # Preserve the primary startup failure even if arbitrary teardown code fails.
            except Exception as cleanup_error:  # noqa: BLE001
                cleanup_errors.append(f"daemon cleanup: {cleanup_error}")
            if cleanup_errors:
                raise RuntimeError(
                    f"{error}; cleanup failures: {' | '.join(cleanup_errors)}"
                ) from error
            raise


def _required_string(value: object, name: str) -> str:
    if not isinstance(value, str) or not value:
        raise TypeError(f"{name} must be a non-empty string")
    return value


def _required_locator(value: object, name: str) -> str:
    if value is None:
        raise TypeError(f"{name} must be a non-empty string")
    result = str(value)
    if not result:
        raise TypeError(f"{name} must be a non-empty string")
    return result
