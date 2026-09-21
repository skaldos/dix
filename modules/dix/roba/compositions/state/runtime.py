from __future__ import annotations

import tomllib
from collections.abc import Callable, Mapping
from copy import deepcopy
from pathlib import Path
from typing import Protocol, cast

from pydantic import BaseModel
from roba import RobaClient
from roba.transport import validate_timeout

from dix.core.composition import CompositionRuntimeContext


class ModelsApi(Protocol):
    def require(self, function_id: str) -> Callable[..., object]: ...


class AccessApi(Protocol):
    def require(self, function_id: str) -> Callable[..., object]: ...


class Runtime:
    """Bind one DIX model to the state of an existing ROBA context."""

    def __init__(
        self,
        *,
        context: CompositionRuntimeContext,
        config: Mapping[str, object],
        models: ModelsApi,
        context_access: AccessApi,
    ) -> None:
        self.context = context
        self.config = config
        if ("context_id" in config) == ("access" in config):
            raise ValueError("configure exactly one of context_id or access")
        self._access_api = context_access
        self._access = (
            context_access.require("resolve")(config["access"]) if "access" in config else None
        )
        self._context_id = (
            _required_string(config["context_id"], "context_id") if "context_id" in config else None
        )
        self._timeout = validate_timeout(config.get("timeout", 5.0))
        model_spec = _load_model_spec(context.config_base_dir, config.get("model"))
        resolved = models.require("resolve")(model_spec)
        if not isinstance(resolved, type) or not issubclass(resolved, BaseModel):
            raise TypeError("state model resolver must return a Pydantic model type")
        self._model_type = resolved

    def get(self) -> dict[str, object]:
        """Read, validate, and detach the modeled ROBA Context state."""
        state = self._remote_context().state()
        if not isinstance(state, Mapping):
            raise TypeError("ROBA context state must be a mapping")
        value = self._model_type.model_validate(deepcopy(dict(state)))
        return cast(dict[str, object], deepcopy(value.model_dump(mode="python")))

    def set(self, values: Mapping[str, object]) -> bool:
        """Validate a complete value, then write changed model fields sequentially."""
        if not isinstance(values, Mapping):
            raise TypeError("ROBA context state value must be a mapping")
        remote = self._remote_context()
        current = self._model_type.model_validate(deepcopy(dict(remote.state())))
        candidate = self._model_type.model_validate(deepcopy(dict(values)))
        current_dump = current.model_dump(mode="python")
        candidate_dump = candidate.model_dump(mode="python")
        if candidate_dump == current_dump:
            return False
        for field_name, field_value in candidate_dump.items():
            if field_value != current_dump.get(field_name):
                remote.set(field_name, deepcopy(field_value))
        return True

    def _remote_context(self):
        credentials = self._access
        if credentials is None:
            credentials = self._access_api.require("from_context")(self._context_id)
        if not isinstance(credentials, Mapping):
            raise TypeError("ROBA context access must be a mapping")
        locator = _required_string(credentials.get("context_locator"), "context_locator")
        token = credentials.get("token")
        if token is not None and (not isinstance(token, str) or not token.strip()):
            raise ValueError("ROBA access token must be a non-empty string or null")
        return RobaClient(env={}, timeout=self._timeout).context(locator=locator, token=token)


def _load_model_spec(config_base_dir: Path, configured_path: object) -> dict[str, object]:
    if not isinstance(configured_path, str) or not configured_path.strip():
        raise ValueError("ROBA state model path must be a non-empty string")
    relative_path = Path(configured_path)
    if relative_path.is_absolute():
        raise ValueError("ROBA state model path must be relative to config base directory")
    root = config_base_dir.expanduser().resolve()
    path = (root / relative_path).resolve()
    if not path.is_relative_to(root):
        raise ValueError(f"ROBA state model path escapes config base directory: {configured_path}")
    if not path.is_file():
        raise ValueError(f"ROBA state model path is not a file: {configured_path}")
    with path.open("rb") as handle:
        return tomllib.load(handle)


def _required_string(value: object, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()
