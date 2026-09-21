from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Protocol

from roba import RobaClient
from roba.identifiers import validate_identifier
from roba.locators import parse_context_locator
from roba.transport import validate_timeout

from dix.core.composition import CompositionRuntimeContext


class Api(Protocol):
    def require(self, function_id: str) -> Callable[..., object]: ...


class Runtime:
    """Explicit access resolution; never fall back from an unprivileged access to an owner."""

    def __init__(self, *, context: CompositionRuntimeContext,
                 config: Mapping[str, object], control: Api) -> None:
        self.control = control
        self.timeout = validate_timeout(config.get("timeout", 5.0))

    def resolve(self, value: object) -> dict[str, str]:
        """Validate a detached direct access without consulting any environment or registry."""
        if not isinstance(value, Mapping) or set(value) != {"context_locator", "token"}:
            raise ValueError("access requires exactly context_locator and token")
        locator = _locator(value["context_locator"])
        token = value["token"]
        if not isinstance(token, str) or not token.strip():
            raise ValueError("access token must be a non-empty string")
        return {"context_locator": locator, "token": token}

    def from_control(self, context_id: str) -> dict[str, str]:
        validate_identifier(context_id, label="context id")
        value = self.control.require("context_credentials")(context_id)
        if not isinstance(value, Mapping):
            raise TypeError("Control credentials must be a mapping")
        return self.resolve({"context_locator": value.get("context_locator"),
                             "token": value.get("owner_token")})

    def from_manager(self, manager_socket: str, assignment_id: str) -> dict[str, str]:
        """The socket is a credential capability, not the target data endpoint."""
        locator = _locator(manager_socket)
        validate_identifier(assignment_id, label="assignment id")
        remote = RobaClient(env={}, timeout=self.timeout).context(locator=locator, token=None)
        return self.resolve(remote.get(assignment_id))


def _locator(value: object) -> str:
    # Avoid echoing arbitrary input: malformed values can contain credentials.
    try:
        if not isinstance(value, str):
            raise TypeError
        locator = parse_context_locator(value)
        if locator.scheme != "unix":
            raise ValueError
    except (TypeError, ValueError):
        raise ValueError("access requires a direct absolute unix Context locator") from None
    return str(locator)
