from __future__ import annotations

from collections.abc import Mapping

from roba import parse_context_locator

from .connection import (
    _CAPABILITY_FIELD_ORDER,
    _CONTEXT_CREATE_FIELDS,
    _CONTEXT_DATA_READ_FIELDS,
    _CONTROL_CONTEXT_FIELDS,
    _INSTANCE_CREATE_FIELDS,
    _INSTANCE_DATA_READ_FIELDS,
    _INSTANCE_FIELDS,
    _SOCKET_CONTEXT_DATA_READ_FIELDS,
    _SOCKET_INSTANCE_CREATE_FIELDS,
    _SOCKET_INSTANCE_DATA_READ_FIELDS,
    _SOCKET_INSTANCE_FIELDS,
)
from .shared import (
    RobaLoomDelegationError,
    RobaLoomStoreDiscoveryError,
    RobaLoomStoreTargetError,
    _environment,
    _metadata_number,
    _metadata_string,
    _optional_string,
    _string_mapping,
    _validate_deleted,
)


def handle_store(runtime, value: object) -> dict[str, object]:
    connection = runtime.materialize_connection(value)
    if runtime._connection_kind(connection) == "basic":
        raise RobaLoomStoreTargetError(
            "ROBA Store target requires Control or direct Context authority"
        )
    return runtime.materialize_store_target({**connection, "target": "store"})


def handle_context_create(runtime, value: object) -> dict[str, object]:
    request = runtime.materialize_context_create_request(value)
    created = runtime.roba_context.require("native_create")(
        control_locator=f"unix:{_metadata_string(request, 'control_socket')}",
        control_token=_metadata_string(request, "control_token"),
        context_id=_metadata_string(request, "context_id"),
        name=_optional_string(request, "name"),
        environment=_environment(request),
        timeout=_metadata_number(request, "timeout"),
    )
    if not isinstance(created, Mapping):
        raise RobaLoomDelegationError(
            "native Context create must return a metadata mapping"
        )
    context_id = _metadata_string(created, "context_id")
    if context_id != request["context_id"]:
        raise RobaLoomDelegationError(
            "native Context create returned a different context_id"
        )
    return runtime.materialize_connection(
        {
            "context_id": context_id,
            "context_locator": f"unix:{_metadata_string(created, 'socket')}",
            "token": _metadata_string(created, "owner_token"),
            "timeout": request["timeout"],
        }
    )


def handle_context_delete(runtime, value: object) -> dict[str, object]:
    request = runtime.materialize_context_delete_request(value)
    deleted = runtime.roba_context.require("native_delete")(
        control_locator=f"unix:{_metadata_string(request, 'control_socket')}",
        control_token=_metadata_string(request, "control_token"),
        context_id=_metadata_string(request, "context_id"),
        environment=_environment(request),
        timeout=_metadata_number(request, "timeout"),
    )
    _validate_deleted(deleted, _metadata_string(request, "context_id"), "Context")
    return runtime.materialize_connection(
        {field: request[field] for field in _CAPABILITY_FIELD_ORDER}
    )


def handle_instance_create(runtime, value: object) -> dict[str, object]:
    request = runtime.materialize_instance_create_request(value)
    created = runtime.roba_instance.require("create")(
        context_access=runtime._connection_access(request),
        instance_id=_metadata_string(request, "instance_id"),
        name=_optional_string(request, "name"),
        state=request["state"],
        timeout=_metadata_number(request, "timeout"),
    )
    if not isinstance(created, Mapping):
        raise RobaLoomDelegationError(
            "native Instance create must return a metadata mapping"
        )
    instance_id = _metadata_string(created, "id")
    if instance_id != request["instance_id"]:
        raise RobaLoomDelegationError(
            "native Instance create returned a different instance id"
        )
    return runtime.materialize_connection({**runtime._context_parent(request), "instance_id": instance_id})


def handle_instance_delete(runtime, value: object) -> dict[str, object]:
    request = runtime.materialize_instance_delete_request(value)
    deleted = runtime.roba_instance.require("delete")(
        context_access=runtime._connection_access(request),
        instance_id=_metadata_string(request, "instance_id"),
        timeout=_metadata_number(request, "timeout"),
    )
    _validate_deleted(deleted, _metadata_string(request, "instance_id"), "Instance")
    return runtime.materialize_connection(runtime._context_parent(request))


def materialize_store_target(runtime, value: object) -> dict[str, object]:
    materialized = runtime._object_strand(runtime.store_target, value, "Store target")
    if materialized.get("target") != "store":
        raise RobaLoomStoreTargetError(
            "ROBA Store target must be exactly 'store'"
        )
    connection = runtime.materialize_connection(
        {key: item for key, item in materialized.items() if key != "target"}
    )
    if runtime._connection_kind(connection) == "basic":
        raise RobaLoomStoreTargetError(
            "ROBA Store target requires Control or direct Context authority"
        )
    return {**connection, "target": "store"}


def materialize_context_create_request(runtime, value: object) -> dict[str, object]:
    request = runtime._object_strand(
        runtime.context_create_request, value, "Context create request"
    )
    parent = runtime.materialize_connection(
        {field: request[field] for field in _CAPABILITY_FIELD_ORDER}
    )
    if runtime._connection_kind(parent) != "capability":
        raise RobaLoomStoreTargetError(
            "Context create requires a daemon capability parent"
        )
    return {
        **parent,
        "context_id": request["context_id"],
        "name": request["name"],
    }


def materialize_instance_create_request(runtime, value: object) -> dict[str, object]:
    mapping = _string_mapping(value, "ROBA Instance create request")
    fields = frozenset(mapping)
    strands = {
        _INSTANCE_CREATE_FIELDS: runtime.instance_create_request,
        _SOCKET_INSTANCE_CREATE_FIELDS: runtime.socket_instance_create_request,
    }
    strand = strands.get(fields)
    if strand is None:
        raise RobaLoomStoreTargetError(
            "ROBA Instance create request does not match an exact variant"
        )
    request = runtime._object_strand(strand, mapping, "Instance create request")
    parent = runtime.materialize_connection(runtime._context_parent(request))
    if runtime._connection_kind(parent) not in {"direct_context", "socket_context"}:
        raise RobaLoomStoreTargetError(
            "Instance create requires a direct Context parent"
        )
    return {
        **parent,
        "instance_id": request["instance_id"],
        "name": request["name"],
        "state": request["state"],
    }


def materialize_context_delete_request(runtime, value: object) -> dict[str, object]:
    request = runtime._object_strand(
        runtime.context_delete_request, value, "Context delete request"
    )
    connection = runtime.materialize_connection(request)
    if runtime._connection_kind(connection) != "control_context":
        raise RobaLoomStoreTargetError(
            "Context delete requires a control-scoped Context connection"
        )
    return connection


def materialize_instance_delete_request(runtime, value: object) -> dict[str, object]:
    mapping = _string_mapping(value, "ROBA Instance delete request")
    strands = {
        _INSTANCE_FIELDS: runtime.instance_delete_request,
        _SOCKET_INSTANCE_FIELDS: runtime.socket_instance_delete_request,
    }
    strand = strands.get(frozenset(mapping))
    if strand is None:
        raise RobaLoomStoreTargetError(
            "ROBA Instance delete request does not match an exact variant"
        )
    request = runtime._object_strand(strand, mapping, "Instance delete request")
    connection = runtime.materialize_connection(request)
    if runtime._connection_kind(connection) not in {"instance", "socket_instance"}:
        raise RobaLoomStoreTargetError(
            "Instance delete requires an Instance connection"
        )
    return connection


def discover_contexts(runtime, value: object) -> list[dict[str, object]]:
    target = runtime.materialize_store_target(value)
    if runtime._connection_kind(runtime._without_target(target)) != "capability":
        raise RobaLoomStoreTargetError(
            "Context discovery requires a daemon capability connection"
        )
    projected = [
        runtime._project_control_context(target, item)
        for item in runtime._contexts(target)
    ]
    projected.sort(key=lambda item: item["context_id"])
    references = [
        runtime._reference(
            "connection",
            f"Use ROBA Context Store {_metadata_string(item, 'context_id')}.",
            item,
        )
        for item in projected
    ]
    request = runtime.materialize_context_create_request(
        {
            **{field: target[field] for field in _CAPABILITY_FIELD_ORDER},
            "context_id": "",
            "name": "",
        }
    )
    references.append(
        runtime._reference(
            "create",
            "Create one native ROBA Context Store.",
            request,
        )
    )
    return references


def discover_instances(runtime, value: object) -> list[dict[str, object]]:
    target = runtime.materialize_store_target(value)
    parent = runtime._without_target(target)
    if runtime._connection_kind(parent) not in {"direct_context", "socket_context"}:
        raise RobaLoomStoreTargetError(
            "Instance discovery requires a direct Context connection"
        )
    projected = [
        runtime.materialize_connection(
            {**parent, "instance_id": _metadata_string(item, "id")}
        )
        for item in runtime._instances(parent)
    ]
    projected.sort(key=lambda item: item["instance_id"])
    references = [
        runtime._reference(
            "connection",
            f"Use ROBA Instance Store {_metadata_string(item, 'instance_id')}.",
            item,
        )
        for item in projected
    ]
    request = runtime.materialize_instance_create_request(
        {
            **parent,
            "instance_id": "",
            "name": "",
            "state": {},
        }
    )
    references.append(
        runtime._reference(
            "create",
            "Create one native ROBA Instance Store.",
            request,
        )
    )
    return references


def _store_offers(runtime, target: Mapping[str, object]) -> list[dict[str, object]]:
    store = runtime.materialize_store_target(target)
    connection = runtime._without_target(store)
    kind = runtime._connection_kind(connection)
    if kind == "capability":
        return runtime.discover_contexts(store)
    if kind in {"direct_context", "socket_context"}:
        return runtime.discover_instances(store)
    if kind == "control_context":
        request = runtime.materialize_context_delete_request(connection)
        return [
            runtime._reference(
                "delete",
                f"Delete ROBA Context Store {_metadata_string(request, 'context_id')}.",
                request,
            )
        ]
    if kind in {"instance", "socket_instance"}:
        request = runtime.materialize_instance_delete_request(connection)
        return [
            runtime._reference(
                "delete",
                f"Delete ROBA Instance Store {_metadata_string(request, 'instance_id')}.",
                request,
            )
        ]
    raise RobaLoomStoreTargetError("unsupported ROBA Store connection variant")


def _materialize_create_request(runtime, value: object) -> dict[str, object]:
    mapping = _string_mapping(value, "ROBA Store create request")
    fields = frozenset(mapping)
    if fields == _CONTEXT_CREATE_FIELDS:
        return runtime.materialize_context_create_request(mapping)
    if fields in {_INSTANCE_CREATE_FIELDS, _SOCKET_INSTANCE_CREATE_FIELDS}:
        return runtime.materialize_instance_create_request(mapping)
    raise RobaLoomStoreTargetError(
        "ROBA Store create request does not match an exact variant"
    )


def _materialize_delete_request(runtime, value: object) -> dict[str, object]:
    mapping = _string_mapping(value, "ROBA Store delete request")
    fields = frozenset(mapping)
    if fields == _CONTROL_CONTEXT_FIELDS:
        return runtime.materialize_context_delete_request(mapping)
    if fields in {_INSTANCE_FIELDS, _SOCKET_INSTANCE_FIELDS}:
        return runtime.materialize_instance_delete_request(mapping)
    if fields in {
        _CONTEXT_DATA_READ_FIELDS,
        _INSTANCE_DATA_READ_FIELDS,
        _SOCKET_CONTEXT_DATA_READ_FIELDS,
        _SOCKET_INSTANCE_DATA_READ_FIELDS,
    }:
        return runtime.materialize_data_delete_request(mapping)
    raise RobaLoomStoreTargetError(
        "ROBA Store delete request does not match an exact variant"
    )


def _contexts(runtime, target: Mapping[str, object]) -> list[dict[str, object]]:
    result = runtime.roba_context.require("native_list")(
        control_locator=f"unix:{_metadata_string(target, 'control_socket')}",
        control_token=_metadata_string(target, "control_token"),
        environment=_environment(target),
        timeout=_metadata_number(target, "timeout"),
    )
    if not isinstance(result, list) or any(
        not isinstance(item, dict) for item in result
    ):
        raise RobaLoomStoreDiscoveryError(
            "ROBA Context discovery must return metadata mappings"
        )
    return result


def _instances(runtime, connection: Mapping[str, object]) -> list[dict[str, object]]:
    result = runtime.roba_instance.require("list")(
        context_access=runtime._connection_access(connection),
        timeout=_metadata_number(connection, "timeout"),
    )
    if not isinstance(result, list) or any(
        not isinstance(item, dict) for item in result
    ):
        raise RobaLoomStoreDiscoveryError(
            "ROBA Instance discovery must return metadata mappings"
        )
    return result


def _project_control_context(
    runtime,
    target: Mapping[str, object],
    metadata: Mapping[str, object],
) -> dict[str, object]:
    socket = _metadata_string(metadata, "socket")
    locator = parse_context_locator(f"unix:{socket}")
    if locator.scheme != "unix":
        raise RobaLoomStoreDiscoveryError(
            "ROBA Control metadata must contain a direct Context socket"
        )
    return runtime.materialize_connection(
        {
            **{field: target[field] for field in _CAPABILITY_FIELD_ORDER},
            "context_id": _metadata_string(metadata, "id"),
            "context_name": _metadata_string(metadata, "name"),
            "context_locator": str(locator),
            "context_created_at": _metadata_string(metadata, "created_at"),
            "context_updated_at": _metadata_string(metadata, "updated_at"),
        }
    )


def _store_effect(
    runtime,
    field: str,
    request: Mapping[str, object],
) -> dict[str, object]:
    result = runtime.store_operations.require("execute")({field: dict(request)})
    if not isinstance(result, Mapping) or set(result) != {field}:
        raise RobaLoomDelegationError(
            "ROBA Store operation must return exactly its selected field"
        )
    connection = result[field]
    return runtime.materialize_connection(connection)
