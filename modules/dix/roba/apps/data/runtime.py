from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from typing import Protocol

from dix.core.application import ApplicationRuntimeContext


class OperationsApi(Protocol):
    def require(self, function_id: str) -> Callable[..., object]: ...


class Runtime:
    """Project native one-key ROBA operations into typed CLI-friendly functions."""

    def __init__(self, *, context: ApplicationRuntimeContext,
                 config: Mapping[str, object], operations: OperationsApi) -> None:
        self.context = context
        self.config = config
        self.operations = operations

    def get(self, *, locator: str, key: str, token: str | None = None,
            instance_id: str = "", timeout: float = 5.0) -> str:
        """Return a JSON rendering so null and string values remain unambiguous on CLI."""
        value = self._invoke("get", locator=locator, token=token, key=key,
                             instance_id=instance_id, timeout=timeout)
        return json.dumps(value, ensure_ascii=False)

    def set(self, *, locator: str, key: str, value_json: str, token: str | None = None,
            instance_id: str = "", timeout: float = 5.0) -> object:
        """Parse one JSON value before any remote write."""
        try:
            value = json.loads(value_json, parse_constant=_reject_non_json_constant)
        except (TypeError, ValueError):
            raise ValueError("value_json must be valid JSON") from None
        return self._invoke("set", locator=locator, token=token, key=key,
                            value=value, instance_id=instance_id, timeout=timeout)

    def delete(self, *, locator: str, key: str, token: str | None = None,
               instance_id: str = "", timeout: float = 5.0) -> object:
        return self._invoke("delete", locator=locator, token=token, key=key,
                            instance_id=instance_id, timeout=timeout)

    def _invoke(self, action: str, *, locator: str, token: str | None,
                key: str, instance_id: str, timeout: float,
                value: object = None) -> object:
        request: dict[str, object] = {
            "access": {"context_locator": locator, "token": token},
            "key": key,
            "instance_id": instance_id,
            "timeout": timeout,
        }
        if action == "set":
            request["value"] = value
        result = self.operations.require("execute")({action: request})
        if not isinstance(result, Mapping) or action not in result:
            raise TypeError("data operation must return the requested result")
        return result[action]


def _reject_non_json_constant(_value: str) -> object:
    raise ValueError("non-JSON numeric constant")
