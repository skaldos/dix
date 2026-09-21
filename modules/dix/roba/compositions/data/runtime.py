from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Protocol

from roba import RobaClient
from roba.identifiers import validate_identifier
from roba.transport import validate_timeout

from dix.core.composition import CompositionRuntimeContext


class AccessApi(Protocol):
    def require(self, function_id: str) -> Callable[..., object]: ...


class Runtime:
    """Operate on one native ROBA key without model-wide state reconciliation."""

    def __init__(self, *, context: CompositionRuntimeContext,
                 config: Mapping[str, object], context_access: AccessApi) -> None:
        self.context = context
        self.config = config
        self.context_access = context_access

    def get(self, *, access: Mapping[str, object], key: str,
            instance_id: str = "", timeout: float = 5.0) -> object:
        return self._client(access, instance_id, timeout).get(key)

    def set(self, *, access: Mapping[str, object], key: str, value: object,
            instance_id: str = "", timeout: float = 5.0) -> dict[str, object]:
        """Perform one native PUT; write-only principals do not need read authority."""
        return self._client(access, instance_id, timeout).set(key, value)

    def delete(self, *, access: Mapping[str, object], key: str,
               instance_id: str = "", timeout: float = 5.0) -> dict[str, object]:
        return self._client(access, instance_id, timeout).delete(key)

    def _client(self, access: Mapping[str, object], instance_id: str, timeout: float):
        credentials = self.context_access.require("resolve")(access)
        if not isinstance(credentials, Mapping):
            raise TypeError("resolved Context access must be a mapping")
        if not isinstance(instance_id, str):
            raise TypeError("instance_id must be a string")
        if instance_id:
            validate_identifier(instance_id, label="instance id")
        return RobaClient(env={}, timeout=validate_timeout(timeout)).context(
            locator=credentials["context_locator"], token=credentials["token"],
            scope=f"id:{instance_id}" if instance_id else None,
        )
