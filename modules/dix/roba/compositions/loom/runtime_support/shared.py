from __future__ import annotations

import os
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Protocol


class DaemonLoomStateError(RuntimeError):
    """Raised when a selected lifecycle edge is stale or state is ambiguous."""


class RobaLoomConnectionError(ValueError):
    """Raised when a value is not one of the explicit ROBA connection variants."""


class RobaLoomStoreTargetError(ValueError):
    """Raised when a recursive ROBA Store target is invalid."""


class RobaLoomStoreDiscoveryError(ValueError):
    """Raised when native topology cannot form exact Store connections."""


class RobaLoomDataTargetError(ValueError):
    """Raised when a recursive ROBA Data target or request is invalid."""


class RobaLoomDataDiscoveryError(ValueError):
    """Raised when authenticated Data discovery violates its public contract."""


class RobaLoomConnectionsError(ValueError):
    """Raised when target-bound principal discovery violates its contract."""


class RobaLoomDelegationError(RuntimeError):
    """Raised when an owner-local Loom dependency violates its closed contract."""


class RobaLoomTargetDispatchError(ValueError):
    """Raised when a provider-local target cannot be dispatched exactly."""


class RobaLoomTargetError(ValueError):
    """Raised when a ROBA daemon target marker or shape is invalid."""


class Api(Protocol):
    def require(self, function_id: str) -> Callable[..., object]: ...


def _references(value: object) -> list[dict[str, object]]:
    if not isinstance(value, list) or any(
        not isinstance(item, dict)
        or set(item) != {"object_id", "description", "value"}
        for item in value
    ):
        raise RobaLoomDelegationError(
            "ROBA Loom dependency must return closed object references"
        )
    return value


def _string_mapping(value: object, label: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping) or any(
        not isinstance(key, str) for key in value
    ):
        raise RobaLoomConnectionError(f"{label} must be a string-keyed mapping")
    return value


def _environment(request: Mapping[str, object]) -> dict[str, str]:
    environment = {
        key: value for key, value in os.environ.items() if not key.startswith("ROBA_")
    }
    environment["ROBA_RUNTIME_ROOT"] = _config_string(request, "runtime_root")
    environment["ROBA_LOGS_ROOT"] = _config_string(request, "logs_root")
    return environment


def _config_string(request: Mapping[str, object], name: str) -> str:
    value = request.get(name)
    if not isinstance(value, str) or not value:
        raise TypeError(
            f"ROBA daemon configuration {name} must be a non-empty string"
        )
    return value


def _metadata_string(values: Mapping[str, object], name: str) -> str:
    value = values.get(name)
    if not isinstance(value, str) or not value:
        raise RobaLoomStoreDiscoveryError(
            f"ROBA Store metadata field {name!r} must be a non-empty string"
        )
    return value


def _metadata_number(values: Mapping[str, object], name: str) -> float:
    value = values.get(name)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise RobaLoomStoreDiscoveryError(
            f"ROBA Store field {name!r} must be a number"
        )
    return float(value)


def _optional_string(values: Mapping[str, object], name: str) -> str:
    value = values.get(name)
    if not isinstance(value, str):
        raise RobaLoomStoreDiscoveryError(
            f"ROBA Store field {name!r} must be a string"
        )
    return value


def _data_key(values: Mapping[str, object]) -> str:
    value = values.get("key")
    if not isinstance(value, str) or not value:
        raise RobaLoomDataTargetError("ROBA Data key must be a non-empty string")
    return value


def _validate_deleted(value: object, expected: str, label: str) -> None:
    if not isinstance(value, Mapping) or value.get("deleted") != expected:
        raise RobaLoomDelegationError(
            f"native {label} delete must confirm the selected Store"
        )


def _non_empty_string(values: Mapping[str, object], name: str, label: str) -> str:
    value = values.get(name)
    if not isinstance(value, str) or not value:
        raise RobaLoomConnectionError(f"{label} field {name!r} must be a non-empty string")
    return value


def _required_creation_string(value: object, label: str) -> str:
    if not isinstance(value, str) or not value:
        raise TypeError(f"ROBA daemon creation {label} must be a non-empty string")
    return value


def _required_integer(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"ROBA daemon creation {label} must be an integer")
    return value


def _required_path(value: object, label: str) -> Path:
    if not isinstance(value, Path):
        raise TypeError(f"ROBA daemon creation {label} must be a path")
    return value
