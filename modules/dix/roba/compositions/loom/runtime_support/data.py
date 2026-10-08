from __future__ import annotations

from collections.abc import Mapping

from .connection import (
    _CONTEXT_DATA_READ_FIELDS,
    _CONTEXT_DATA_WRITE_FIELDS,
    _DIRECT_CONTEXT_FIELDS,
    _INSTANCE_DATA_READ_FIELDS,
    _INSTANCE_DATA_WRITE_FIELDS,
    _INSTANCE_FIELDS,
    _SOCKET_CONTEXT_DATA_READ_FIELDS,
    _SOCKET_CONTEXT_DATA_WRITE_FIELDS,
    _SOCKET_CONTEXT_FIELDS,
    _SOCKET_INSTANCE_DATA_READ_FIELDS,
    _SOCKET_INSTANCE_DATA_WRITE_FIELDS,
    _SOCKET_INSTANCE_FIELDS,
    _connection_token,
)
from .shared import (
    RobaLoomDataDiscoveryError,
    RobaLoomDataTargetError,
    RobaLoomDelegationError,
    _data_key,
    _metadata_number,
    _metadata_string,
    _string_mapping,
)


def handle_data(runtime, value: object) -> dict[str, object]:
    connection = runtime.materialize_connection(value)
    if runtime._connection_kind(connection) == "basic":
        raise RobaLoomDataTargetError(
            "ROBA Data target requires Control or direct Context authority"
        )
    return runtime.materialize_data_target({**connection, "target": "data"})


def handle_data_list(runtime, value: object) -> list[str]:
    request = runtime.materialize_data_list_request(value)
    keys = runtime.roba_data.require("keys")(
        access=runtime._data_access(request),
        instance_id=runtime._data_instance_id(request),
        timeout=_metadata_number(request, "timeout"),
    )
    return runtime.materialize_data_keys(keys)


def handle_data_read(runtime, value: object) -> object:
    request = runtime.materialize_data_read_request(value)
    key = _data_key(request)
    return runtime.roba_data.require("get")(
        access=runtime._data_access(request),
        key=key,
        instance_id=runtime._data_instance_id(request),
        timeout=_metadata_number(request, "timeout"),
    )


def handle_data_write(runtime, value: object) -> object:
    request = runtime.materialize_data_write_request(value)
    key = _data_key(request)
    result = runtime.roba_data.require("set")(
        access=runtime._data_access(request),
        key=key,
        value=request["value"],
        instance_id=runtime._data_instance_id(request),
        timeout=_metadata_number(request, "timeout"),
    )
    if (
        not isinstance(result, Mapping)
        or result.get("key") != key
        or "value" not in result
    ):
        raise RobaLoomDelegationError(
            "native ROBA Data write must confirm key and value"
        )
    return result["value"]


def handle_data_delete(runtime, value: object) -> str:
    request = runtime.materialize_data_delete_request(value)
    key = _data_key(request)
    result = runtime.roba_data.require("delete")(
        access=runtime._data_access(request),
        key=key,
        instance_id=runtime._data_instance_id(request),
        timeout=_metadata_number(request, "timeout"),
    )
    if not isinstance(result, Mapping) or result.get("deleted") != key:
        raise RobaLoomDelegationError(
            "native ROBA Data delete must confirm the selected key"
        )
    return key


def materialize_data_target(runtime, value: object) -> dict[str, object]:
    materialized = runtime._object_strand(runtime.data_target, value, "Data target")
    if materialized.get("target") != "data":
        raise RobaLoomDataTargetError(
            "ROBA Data target must be exactly 'data'"
        )
    connection = runtime.materialize_connection(
        {key: item for key, item in materialized.items() if key != "target"}
    )
    if runtime._connection_kind(connection) == "basic":
        raise RobaLoomDataTargetError(
            "ROBA Data target requires Control or direct Context authority"
        )
    return {**connection, "target": "data"}


def materialize_data_list_request(runtime, value: object) -> dict[str, object]:
    return runtime._materialize_data_request(value, "list")


def materialize_data_read_request(runtime, value: object) -> dict[str, object]:
    return runtime._materialize_data_request(value, "read")


def materialize_data_write_request(runtime, value: object) -> dict[str, object]:
    return runtime._materialize_data_request(value, "write")


def materialize_data_delete_request(runtime, value: object) -> dict[str, object]:
    return runtime._materialize_data_request(value, "delete")


def materialize_data_keys(runtime, value: object) -> list[str]:
    result = runtime.data_keys.require("execute")(value)
    if not isinstance(result, list) or any(
        not isinstance(key, str) or not key for key in result
    ):
        raise RobaLoomDataDiscoveryError(
            "ROBA Data keys must be non-empty strings"
        )
    if result != sorted(set(result)):
        raise RobaLoomDataDiscoveryError(
            "ROBA Data keys must be sorted and unique"
        )
    return result


def materialize_data_value(runtime, value: object) -> object:
    return runtime.data_value.require("execute")(value)


def materialize_data_deleted(runtime, value: object) -> str:
    result = runtime.data_deleted.require("execute")(value)
    if not isinstance(result, str) or not result:
        raise RobaLoomDataDiscoveryError(
            "ROBA deleted Data key must be a non-empty string"
        )
    return result


def discover_data(runtime, value: object) -> list[dict[str, object]]:
    target = runtime.materialize_data_target(value)
    connection = runtime._without_target(target)
    kind = runtime._connection_kind(connection)
    if kind == "capability":
        projected = [
            runtime._project_control_context(target, item)
            for item in runtime._contexts(target)
        ]
        projected.sort(key=lambda item: item["context_id"])
        return [
            runtime._reference(
                "connection",
                f"Use ROBA Context Data {_metadata_string(item, 'context_id')}.",
                item,
            )
            for item in projected
        ]
    if kind == "control_context":
        return []

    principal = runtime._principal(connection)
    references: list[dict[str, object]] = []
    if kind in {"direct_context", "socket_context"}:
        for instance_id in runtime._data_instance_ids(connection, principal):
            child = runtime.materialize_connection(
                {**connection, "instance_id": instance_id}
            )
            references.append(
                runtime._reference(
                    "connection",
                    f"Use ROBA Instance Data {instance_id}.",
                    child,
                )
            )
        resource = "context"
    elif kind in {"instance", "socket_instance"}:
        resource = f"instance:{_metadata_string(connection, 'instance_id')}"
    else:
        raise RobaLoomDataTargetError(
            "unsupported ROBA Data connection variant"
        )

    capabilities = runtime._data_capabilities(principal, resource)
    for object_id in ("list", "read", "write", "delete"):
        required = "read" if object_id in {"list", "read"} else "write"
        if required not in capabilities:
            continue
        request_value: dict[str, object] = dict(connection)
        if object_id in {"read", "write", "delete"}:
            request_value["key"] = ""
        if object_id == "write":
            request_value["value"] = None
        materializer = getattr(runtime, f"materialize_data_{object_id}_request")
        request = materializer(request_value)
        references.append(
            runtime._reference(
                object_id,
                f"{object_id.capitalize()} ROBA Data in the selected scope.",
                request,
            )
        )
    return references


def _materialize_data_request(
    runtime,
    value: object,
    operation: str,
) -> dict[str, object]:
    mapping = _string_mapping(value, f"ROBA Data {operation} request")
    fields = frozenset(mapping)
    if operation == "list":
        variants = {
            _DIRECT_CONTEXT_FIELDS: runtime.data_context_list_request,
            _INSTANCE_FIELDS: runtime.data_instance_list_request,
            _SOCKET_CONTEXT_FIELDS: runtime.data_socket_context_list_request,
            _SOCKET_INSTANCE_FIELDS: runtime.data_socket_instance_list_request,
        }
    elif operation in {"read", "delete"}:
        variants = {
            _CONTEXT_DATA_READ_FIELDS: (
                runtime.data_context_read_request
                if operation == "read"
                else runtime.data_context_delete_request
            ),
            _INSTANCE_DATA_READ_FIELDS: (
                runtime.data_instance_read_request
                if operation == "read"
                else runtime.data_instance_delete_request
            ),
            _SOCKET_CONTEXT_DATA_READ_FIELDS: (
                runtime.data_socket_context_read_request
                if operation == "read"
                else runtime.data_socket_context_delete_request
            ),
            _SOCKET_INSTANCE_DATA_READ_FIELDS: (
                runtime.data_socket_instance_read_request
                if operation == "read"
                else runtime.data_socket_instance_delete_request
            ),
        }
    elif operation == "write":
        variants = {
            _CONTEXT_DATA_WRITE_FIELDS: runtime.data_context_write_request,
            _INSTANCE_DATA_WRITE_FIELDS: runtime.data_instance_write_request,
            _SOCKET_CONTEXT_DATA_WRITE_FIELDS: runtime.data_socket_context_write_request,
            _SOCKET_INSTANCE_DATA_WRITE_FIELDS: runtime.data_socket_instance_write_request,
        }
    else:
        raise RobaLoomDataTargetError("unsupported ROBA Data request operation")
    strand = variants.get(fields)
    if strand is None:
        raise RobaLoomDataTargetError(
            f"ROBA Data {operation} request does not match an exact variant"
        )
    request = runtime._object_strand(strand, mapping, f"Data {operation} request")
    runtime.materialize_connection(runtime._request_connection(request))
    return request


def _data_effect(
    runtime,
    operation: str,
    request: Mapping[str, object],
) -> object:
    scope = "instance" if "instance_id" in request else "context"
    prefix = "socket_" if "token" not in request else ""
    field = f"{prefix}{scope}_{operation}"
    result = runtime.data_operations.require("execute")({field: dict(request)})
    if not isinstance(result, Mapping) or set(result) != {field}:
        raise RobaLoomDelegationError(
            "ROBA Data operation must return exactly its selected field"
        )
    return result[field]


def _data_access(request: Mapping[str, object]) -> dict[str, object]:
    return {
        "context_locator": _metadata_string(request, "context_locator"),
        "token": _connection_token(request),
    }


def _data_instance_id(request: Mapping[str, object]) -> str:
    value = request.get("instance_id", "")
    if not isinstance(value, str):
        raise RobaLoomDataTargetError(
            "ROBA Data instance_id must be a string"
        )
    return value


def _principal(runtime, connection: Mapping[str, object]) -> dict[str, object]:
    result = runtime.roba_context_access.require("inspect")(
        runtime._connection_access(connection),
        timeout=_metadata_number(connection, "timeout"),
    )
    if not isinstance(result, Mapping) or set(result) != {"context", "principal"}:
        raise RobaLoomDataDiscoveryError(
            "authenticated Context inspection must return context and principal"
        )
    context = result["context"]
    principal = result["principal"]
    if not isinstance(context, Mapping) or not isinstance(principal, Mapping):
        raise RobaLoomDataDiscoveryError(
            "authenticated Context inspection payloads must be mappings"
        )
    if context.get("id") != connection.get("context_id"):
        raise RobaLoomDataDiscoveryError(
            "authenticated Context id does not match the Data connection"
        )
    owner = principal.get("owner")
    access = principal.get("access")
    if type(owner) is not bool or not isinstance(access, Mapping):
        raise RobaLoomDataDiscoveryError(
            "authenticated principal must expose owner and access"
        )
    for resource, capabilities in access.items():
        if not isinstance(resource, str) or not isinstance(capabilities, list) or any(
            capability not in {"read", "write", "manage", "grant"}
            for capability in capabilities
        ):
            raise RobaLoomDataDiscoveryError(
                "authenticated principal access is invalid"
            )
    return dict(principal)


def _data_instance_ids(
    runtime,
    connection: Mapping[str, object],
    principal: Mapping[str, object],
) -> list[str]:
    access = principal["access"]
    assert isinstance(access, Mapping)
    explicit = {
        resource.removeprefix("instance:")
        for resource, capabilities in access.items()
        if isinstance(resource, str)
        and resource.startswith("instance:")
        and isinstance(capabilities, list)
        and ({"read", "write"} & set(capabilities))
    }
    if principal["owner"] is True:
        explicit.update(
            _metadata_string(item, "id") for item in runtime._instances(connection)
        )
    elif "read" in runtime._data_capabilities(principal, "context"):
        visible = {
            _metadata_string(item, "id") for item in runtime._instances(connection)
        }
        explicit.intersection_update(visible)
    return sorted(explicit)


def _data_capabilities(
    principal: Mapping[str, object],
    resource: str,
) -> frozenset[str]:
    if principal.get("owner") is True:
        return frozenset({"read", "write"})
    access = principal.get("access")
    if not isinstance(access, Mapping):
        return frozenset()
    capabilities = access.get(resource, [])
    if not isinstance(capabilities, list):
        return frozenset()
    return frozenset(
        item for item in capabilities if item in {"read", "write"}
    )
