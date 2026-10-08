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
                 config: Mapping[str, object], roba_context: Api) -> None:
        self.roba_context = roba_context
        self.timeout = validate_timeout(config.get("timeout", 5.0))

    def resolve(self, value: object) -> dict[str, str | None]:
        """Validate a detached direct access without consulting any environment or registry."""
        if not isinstance(value, Mapping) or set(value) != {"context_locator", "token"}:
            raise ValueError("access requires exactly context_locator and token")
        locator = _locator(value["context_locator"])
        token = value["token"]
        if token is not None and (not isinstance(token, str) or not token.strip()):
            raise ValueError("access token must be a non-empty string or null")
        return {"context_locator": locator, "token": token}

    def from_context(self, context_id: str) -> dict[str, str | None]:
        validate_identifier(context_id, label="context id")
        value = self.roba_context.require("credentials")(context_id)
        if not isinstance(value, Mapping):
            raise TypeError("Context credentials must be a mapping")
        return self.resolve({"context_locator": value.get("context_locator"),
                             "token": value.get("owner_token")})

    def inspect(
        self,
        access: Mapping[str, object],
        timeout: float = 5.0,
    ) -> dict[str, object]:
        """Return the public Context and principal reported by authenticated connect."""
        credentials = self.resolve(access)
        result = RobaClient(env={}, timeout=validate_timeout(timeout)).context(
            locator=credentials["context_locator"],
            token=credentials["token"],
            scope=None,
        ).connect()
        if not isinstance(result, Mapping) or set(result) != {"context", "principal"}:
            raise TypeError("ROBA Context connect must return context and principal")
        context = result["context"]
        principal = result["principal"]
        if not isinstance(context, Mapping) or not isinstance(principal, Mapping):
            raise TypeError("ROBA Context connect payloads must be mappings")
        return {"context": dict(context), "principal": dict(principal)}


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
