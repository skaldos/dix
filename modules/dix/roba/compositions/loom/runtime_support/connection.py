from __future__ import annotations

from collections.abc import Mapping

from roba import parse_context_locator, parse_control_locator

from .shared import (
    RobaLoomConnectionError,
    _metadata_string,
    _non_empty_string,
    _string_mapping,
)

_CONFIG_FIELDS = ("daemon_id", "runtime_root", "logs_root", "timeout")
_BASIC_FIELDS = frozenset(_CONFIG_FIELDS)
_CAPABILITY_FIELD_ORDER = (
    "daemon_id",
    "runtime_root",
    "logs_root",
    "timeout",
    "pid",
    "daemon_socket",
    "control_socket",
    "control_token",
)
_CAPABILITY_FIELDS = frozenset(_CAPABILITY_FIELD_ORDER)
_CONTEXT_METADATA_FIELDS = (
    "context_id",
    "context_name",
    "context_locator",
    "context_created_at",
    "context_updated_at",
)
_CONTROL_CONTEXT_FIELD_ORDER = _CAPABILITY_FIELD_ORDER + _CONTEXT_METADATA_FIELDS
_CONTROL_CONTEXT_FIELDS = frozenset(_CONTROL_CONTEXT_FIELD_ORDER)
_DIRECT_CONTEXT_FIELD_ORDER = (
    "context_id",
    "context_locator",
    "token",
    "timeout",
)
_DIRECT_CONTEXT_FIELDS = frozenset(_DIRECT_CONTEXT_FIELD_ORDER)
_INSTANCE_FIELD_ORDER = _DIRECT_CONTEXT_FIELD_ORDER + ("instance_id",)
_INSTANCE_FIELDS = frozenset(_INSTANCE_FIELD_ORDER)
_SOCKET_CONTEXT_FIELD_ORDER = (
    "context_id",
    "context_locator",
    "timeout",
)
_SOCKET_CONTEXT_FIELDS = frozenset(_SOCKET_CONTEXT_FIELD_ORDER)
_SOCKET_INSTANCE_FIELD_ORDER = _SOCKET_CONTEXT_FIELD_ORDER + ("instance_id",)
_SOCKET_INSTANCE_FIELDS = frozenset(_SOCKET_INSTANCE_FIELD_ORDER)
_CONTEXT_CREATE_FIELDS = _CAPABILITY_FIELDS | {"context_id", "name"}
_INSTANCE_CREATE_FIELDS = _DIRECT_CONTEXT_FIELDS | {"instance_id", "name", "state"}
_SOCKET_INSTANCE_CREATE_FIELDS = _SOCKET_CONTEXT_FIELDS | {
    "instance_id",
    "name",
    "state",
}
_CONTEXT_DATA_READ_FIELDS = _DIRECT_CONTEXT_FIELDS | {"key"}
_CONTEXT_DATA_WRITE_FIELDS = _CONTEXT_DATA_READ_FIELDS | {"value"}
_INSTANCE_DATA_READ_FIELDS = _INSTANCE_FIELDS | {"key"}
_INSTANCE_DATA_WRITE_FIELDS = _INSTANCE_DATA_READ_FIELDS | {"value"}
_SOCKET_CONTEXT_DATA_READ_FIELDS = _SOCKET_CONTEXT_FIELDS | {"key"}
_SOCKET_CONTEXT_DATA_WRITE_FIELDS = _SOCKET_CONTEXT_DATA_READ_FIELDS | {"value"}
_SOCKET_INSTANCE_DATA_READ_FIELDS = _SOCKET_INSTANCE_FIELDS | {"key"}
_SOCKET_INSTANCE_DATA_WRITE_FIELDS = _SOCKET_INSTANCE_DATA_READ_FIELDS | {"value"}
_CONNECTION_CREATE_FIELDS = {
    "connection_id",
    "name",
    "read",
    "write",
    "manage",
    "grant",
}
_CONTEXT_CONNECTION_CREATE_FIELDS = _DIRECT_CONTEXT_FIELDS | _CONNECTION_CREATE_FIELDS
_INSTANCE_CONNECTION_CREATE_FIELDS = _INSTANCE_FIELDS | _CONNECTION_CREATE_FIELDS


def materialize_connection(runtime, value: object) -> dict[str, object]:
    mapping = _string_mapping(value, "ROBA connection")
    fields = frozenset(mapping)
    if fields == _BASIC_FIELDS:
        result = runtime.daemon_config.require("execute")(mapping)
        kind = "basic"
    elif fields == _CAPABILITY_FIELDS:
        result = runtime.capability_connection.require("execute")(mapping)
        kind = "capability"
    elif fields == _CONTROL_CONTEXT_FIELDS:
        result = runtime.control_context_connection.require("execute")(mapping)
        kind = "control_context"
    elif fields == _DIRECT_CONTEXT_FIELDS:
        result = runtime.direct_context_connection.require("execute")(mapping)
        kind = "direct_context"
    elif fields == _INSTANCE_FIELDS:
        result = runtime.instance_connection.require("execute")(mapping)
        kind = "instance"
    elif fields == _SOCKET_CONTEXT_FIELDS:
        result = runtime.socket_context_connection.require("execute")(mapping)
        kind = "socket_context"
    elif fields == _SOCKET_INSTANCE_FIELDS:
        result = runtime.socket_instance_connection.require("execute")(mapping)
        kind = "socket_instance"
    else:
        raise RobaLoomConnectionError(
            "ROBA connection fields do not match an exact Store variant"
        )
    if not isinstance(result, dict):
        raise TypeError("ROBA connection Strand must return a dictionary")
    runtime._validate_connection(result, kind)
    return result


def _validate_connection(runtime, value: Mapping[str, object], kind: str) -> None:
    if kind in {"capability", "control_context"}:
        for field in (
            "daemon_id",
            "runtime_root",
            "logs_root",
            "daemon_socket",
            "control_socket",
            "control_token",
        ):
            _non_empty_string(value, field, "ROBA capability connection")
        parse_control_locator(f"unix:{value['control_socket']}")
    if kind in {
        "control_context",
        "direct_context",
        "instance",
        "socket_context",
        "socket_instance",
    }:
        _non_empty_string(value, "context_id", "ROBA Context connection")
        locator = parse_context_locator(
            _non_empty_string(value, "context_locator", "ROBA Context connection")
        )
        if locator.scheme != "unix":
            raise RobaLoomConnectionError(
                "ROBA Context connection requires a direct unix: locator"
            )
    if kind == "control_context":
        for field in ("context_name", "context_created_at", "context_updated_at"):
            _non_empty_string(value, field, "ROBA control-scoped Context connection")
    if kind in {"direct_context", "instance"}:
        _non_empty_string(value, "token", "ROBA direct Context connection")
    if kind in {"instance", "socket_instance"}:
        _non_empty_string(value, "instance_id", "ROBA Instance connection")


def _connection_kind(value: Mapping[str, object]) -> str:
    fields = frozenset(value)
    if fields == _BASIC_FIELDS:
        return "basic"
    if fields == _CAPABILITY_FIELDS:
        return "capability"
    if fields == _CONTROL_CONTEXT_FIELDS:
        return "control_context"
    if fields == _DIRECT_CONTEXT_FIELDS:
        return "direct_context"
    if fields == _INSTANCE_FIELDS:
        return "instance"
    if fields == _SOCKET_CONTEXT_FIELDS:
        return "socket_context"
    if fields == _SOCKET_INSTANCE_FIELDS:
        return "socket_instance"
    raise RobaLoomConnectionError(
        "ROBA connection fields do not match an exact Store variant"
    )


def _without_target(value: Mapping[str, object]) -> dict[str, object]:
    return {key: item for key, item in value.items() if key != "target"}


def _connection_token(value: Mapping[str, object]) -> str | None:
    if "token" not in value:
        return None
    return _metadata_string(value, "token")


def _connection_access(runtime, value: Mapping[str, object]) -> dict[str, object]:
    return {
        "context_locator": _metadata_string(value, "context_locator"),
        "token": runtime._connection_token(value),
    }


def _context_parent(value: Mapping[str, object]) -> dict[str, object]:
    fields = (
        _DIRECT_CONTEXT_FIELD_ORDER
        if "token" in value
        else _SOCKET_CONTEXT_FIELD_ORDER
    )
    return {field: value[field] for field in fields}


def _request_connection(value: Mapping[str, object]) -> dict[str, object]:
    if "token" in value:
        fields = (
            _INSTANCE_FIELD_ORDER
            if "instance_id" in value
            else _DIRECT_CONTEXT_FIELD_ORDER
        )
    else:
        fields = (
            _SOCKET_INSTANCE_FIELD_ORDER
            if "instance_id" in value
            else _SOCKET_CONTEXT_FIELD_ORDER
        )
    return {field: value[field] for field in fields}
