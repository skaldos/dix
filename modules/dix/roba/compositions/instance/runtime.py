from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from typing import Protocol

from roba import RobaClient
from roba.transport import validate_timeout

from dix.core.composition import CompositionRuntimeContext


class AccessApi(Protocol):
    def require(self, function_id: str) -> Callable[..., object]: ...


class Runtime:
    """Forward explicit Instance topology operations to the native ROBA Context."""

    def __init__(
        self,
        *,
        context: CompositionRuntimeContext,
        config: Mapping[str, object],
        context_access: AccessApi,
        create_request: AccessApi,
        snapshot_request: AccessApi,
        delete_request: AccessApi,
        knot: AccessApi,
    ) -> None:
        self.context = context
        self.config = config
        self.context_access = context_access
        self.create_request = create_request
        self.snapshot_request = snapshot_request
        self.delete_request = delete_request
        self.knot = knot

    def execute(self, value: object) -> dict[str, object]:
        result = self.knot.require("execute")(value)
        if not isinstance(result, dict):
            raise TypeError("Norn Knot must return a result mapping")
        return result

    def handle_create(self, value: object) -> object:
        request = self.create_request.require("execute")(value)
        if not isinstance(request, Mapping):
            raise TypeError("request strand must return a mapping")
        return self.create(
            context_access=request["context_access"],
            instance_id=request["instance_id"],
            name=request["name"],
            state=request["state"],
            timeout=request["timeout"],
        )

    def handle_snapshot(self, value: object) -> object:
        request = self.snapshot_request.require("execute")(value)
        if not isinstance(request, Mapping):
            raise TypeError("request strand must return a mapping")
        return self.snapshot(
            context_access=request["context_access"],
            instance_id=request["instance_id"],
            timeout=request["timeout"],
        )

    def handle_delete(self, value: object) -> object:
        request = self.delete_request.require("execute")(value)
        if not isinstance(request, Mapping):
            raise TypeError("request strand must return a mapping")
        return self.delete(
            context_access=request["context_access"],
            instance_id=request["instance_id"],
            timeout=request["timeout"],
        )

    def create(self, *, context_access: Mapping[str, object], instance_id: str,
               name: str = "", state: Mapping[str, object] | None = None,
               timeout: float = 5.0) -> dict[str, object]:
        """Create exactly one Instance; never grant or store a principal here."""
        initial = _initial_state(state)
        return self._client(context_access, timeout).instance_create(
            instance_id=instance_id, name=name or None, state=initial,
        )

    def snapshot(self, *, context_access: Mapping[str, object], instance_id: str,
                 timeout: float = 5.0) -> dict[str, object]:
        return self._client(context_access, timeout).instance_snapshot(instance_id=instance_id)

    def list(
        self,
        *,
        context_access: Mapping[str, object],
        timeout: float = 5.0,
    ) -> list[dict[str, object]]:
        """List the real Instance topology visible to this Context principal."""
        instances = self._client(context_access, timeout).instances()
        fields = {"id", "name", "created_at", "updated_at"}
        if not isinstance(instances, list) or any(
            not isinstance(item, Mapping) or set(item) != fields
            or any(not isinstance(value, str) for value in item.values())
            for item in instances
        ):
            raise TypeError("ROBA Instance enumeration must contain fixed metadata records")
        return [dict(item) for item in sorted(instances, key=lambda item: item["id"])]

    def delete(self, *, context_access: Mapping[str, object], instance_id: str,
               timeout: float = 5.0) -> dict[str, object]:
        return self._client(context_access, timeout).instance_delete(instance_id=instance_id)

    def _client(self, access: Mapping[str, object], timeout: float):
        credentials = self.context_access.require("resolve")(access)
        if not isinstance(credentials, Mapping):
            raise TypeError("resolved Context access must be a mapping")
        return RobaClient(env={}, timeout=validate_timeout(timeout)).context(
            locator=credentials["context_locator"], token=credentials["token"],
            scope=None,
        )


def _initial_state(value: Mapping[str, object] | None) -> dict[str, object]:
    if value is None:
        return {}
    if not isinstance(value, Mapping) or any(not isinstance(key, str) for key in value):
        raise ValueError("initial state must be a JSON object")
    result = dict(value)
    try:
        json.dumps(result, allow_nan=False)
    except (TypeError, ValueError):
        raise ValueError("initial state must be a JSON object") from None
    return result
