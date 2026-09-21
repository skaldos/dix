from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Protocol

from roba import RobaClient
from roba.transport import validate_timeout

from dix.core.composition import CompositionRuntimeContext


class AccessApi(Protocol):
    def require(self, function_id: str) -> Callable[..., object]: ...


class Runtime:
    """Expose native ROBA token management without a separate credential store."""

    def __init__(self, *, context: CompositionRuntimeContext,
                 config: Mapping[str, object], context_access: AccessApi) -> None:
        self.context = context
        self.config = config
        self.context_access = context_access

    def create(self, *, context_access: Mapping[str, object], token_id: str,
               name: str = "", read: Sequence[str] = (), write: Sequence[str] = (),
               manage: Sequence[str] = (), grant: Sequence[str] = (),
               timeout: float = 5.0) -> dict[str, object]:
        """Return the native creation result; the one-time token secret is not retained."""
        client = self._client(context_access, timeout)
        return client.token_create(
            token_id=token_id, name=name or None,
            read=_resources(read), write=_resources(write),
            manage=_resources(manage), grant=_resources(grant),
        )

    def list(self, *, context_access: Mapping[str, object],
             timeout: float = 5.0) -> list[dict[str, object]]:
        return self._client(context_access, timeout).tokens()

    def info(self, *, context_access: Mapping[str, object], token_id: str,
             timeout: float = 5.0) -> dict[str, object]:
        return self._client(context_access, timeout).token_info(token_id=token_id)

    def access(self, *, context_access: Mapping[str, object], token_id: str,
               read: Sequence[str] = (), write: Sequence[str] = (),
               manage: Sequence[str] = (), grant: Sequence[str] = (),
               timeout: float = 5.0) -> dict[str, object]:
        """Replace the entire ACL; no implicit read or grant augmentation."""
        client = self._client(context_access, timeout)
        return client.token_access(
            token_id=token_id,
            read=_resources(read), write=_resources(write),
            manage=_resources(manage), grant=_resources(grant),
        )

    def delete(self, *, context_access: Mapping[str, object], token_id: str,
               timeout: float = 5.0) -> dict[str, object]:
        return self._client(context_access, timeout).token_delete(token_id=token_id)

    def _client(self, access: Mapping[str, object], timeout: float):
        credentials = self.context_access.require("resolve")(access)
        if not isinstance(credentials, Mapping):
            raise TypeError("resolved Context access must be a mapping")
        return RobaClient(env={}, timeout=validate_timeout(timeout)).context(
            locator=credentials["context_locator"], token=credentials["token"],
        )


def _resources(values: Sequence[str]) -> list[str]:
    if isinstance(values, (str, bytes)) or not isinstance(values, Sequence):
        raise TypeError("capabilities must be a sequence of resource strings")
    if any(not isinstance(value, str) for value in values):
        raise TypeError("capabilities must contain only resource strings")
    return list(values)
