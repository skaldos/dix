from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from typing import Protocol

from dix.core.application import ApplicationRuntimeContext


class OperationsApi(Protocol):
    def require(self, function_id: str) -> Callable[..., object]: ...


class Runtime:
    """Expose native Instance topology via concrete CLI-friendly arguments."""

    def __init__(self, *, context: ApplicationRuntimeContext,
                 config: Mapping[str, object], operations: OperationsApi) -> None:
        self.context = context
        self.config = config
        self.operations = operations

    def create(self, *, locator: str, instance_id: str, token: str | None = None,
               name: str = "", state_json: str = "{}", timeout: float = 5.0) -> object:
        """Parse one JSON object before invoking any remote create."""
        try:
            state = json.loads(state_json, parse_constant=_reject_non_json_constant)
            if not isinstance(state, dict):
                raise TypeError
            json.dumps(state, allow_nan=False)
        except (TypeError, ValueError):
            raise ValueError("state_json must be one valid JSON object") from None
        return self._invoke("create", locator=locator, token=token,
                            instance_id=instance_id, name=name, state=state,
                            timeout=timeout)

    def snapshot(self, *, locator: str, instance_id: str, token: str | None = None,
                 timeout: float = 5.0) -> object:
        return self._invoke("snapshot", locator=locator, token=token,
                            instance_id=instance_id, timeout=timeout)

    def delete(self, *, locator: str, instance_id: str, token: str | None = None,
               timeout: float = 5.0) -> object:
        return self._invoke("delete", locator=locator, token=token,
                            instance_id=instance_id, timeout=timeout)

    def _invoke(self, action: str, *, locator: str, token: str | None,
                instance_id: str, timeout: float, name: str = "",
                state: dict[str, object] | None = None) -> object:
        request: dict[str, object] = {
            "context_access": {"context_locator": locator, "token": token},
            "instance_id": instance_id,
            "timeout": timeout,
        }
        if action == "create":
            request.update(name=name, state=state)
        result = self.operations.require("execute")({action: request})
        if not isinstance(result, Mapping) or action not in result:
            raise TypeError("instance operation must return the requested result")
        return result[action]


def _reject_non_json_constant(_value: str) -> object:
    raise ValueError("non-JSON numeric constant")
