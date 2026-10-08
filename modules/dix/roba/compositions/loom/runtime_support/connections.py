from __future__ import annotations

from collections.abc import Mapping

from roba import parse_context_locator

from .connection import (
    _CONTEXT_CONNECTION_CREATE_FIELDS,
    _INSTANCE_CONNECTION_CREATE_FIELDS,
)
from .shared import (
    RobaLoomConnectionsError,
    RobaLoomDelegationError,
    _metadata_number,
    _metadata_string,
    _non_empty_string,
    _optional_string,
    _string_mapping,
)


def handle_connections(runtime, value: object) -> dict[str, object]:
    connection = runtime.materialize_connection(value)
    if runtime._connection_kind(connection) not in {"direct_context", "instance"}:
        raise RobaLoomConnectionsError(
            "ROBA Connections target requires a token-based direct connection"
        )
    return runtime.materialize_connections_target(
        {**connection, "target": "connections"}
    )


def handle_create_token(runtime, value: object) -> dict[str, object]:
    request = runtime.materialize_connection_token_create_request(value)
    resource, capabilities = runtime._connection_create_capabilities(request)
    created = runtime.roba_token.require("create")(
        context_access=runtime._connection_access(request),
        token_id=_non_empty_string(
            request, "connection_id", "ROBA token create request"
        ),
        name=_optional_string(request, "name"),
        timeout=_metadata_number(request, "timeout"),
        **capabilities,
    )
    if not isinstance(created, Mapping):
        raise RobaLoomDelegationError(
            "native ROBA token create must return a mapping"
        )
    secret = _non_empty_string(created, "token", "ROBA token create result")
    record = runtime.materialize_connection_token(
        {key: item for key, item in created.items() if key != "token"}
    )
    runtime._validate_created_principal(record, request, resource)
    connection = {
        **runtime._context_parent(request),
        "token": secret,
    }
    if "instance_id" in request:
        connection["instance_id"] = request["instance_id"]
    return runtime.materialize_connection(connection)


def handle_create_socket(runtime, value: object) -> dict[str, object]:
    request = runtime.materialize_connection_socket_create_request(value)
    resource, capabilities = runtime._connection_create_capabilities(request)
    created = runtime.roba_socket.require("create")(
        context_access=runtime._connection_access(request),
        socket_id=_non_empty_string(
            request, "connection_id", "ROBA socket create request"
        ),
        name=_optional_string(request, "name"),
        timeout=_metadata_number(request, "timeout"),
        **capabilities,
    )
    if not isinstance(created, Mapping):
        raise RobaLoomDelegationError(
            "native ROBA socket create must return a mapping"
        )
    record = runtime._object_strand(
        runtime.connection_socket_record, created, "public socket create result"
    )
    runtime._validate_principal_record(record, "socket")
    runtime._validate_created_principal(record, request, resource)
    connection = {
        "context_id": request["context_id"],
        "context_locator": record["locator"],
        "timeout": request["timeout"],
    }
    if "instance_id" in request:
        connection["instance_id"] = request["instance_id"]
    return runtime.materialize_connection(connection)


def materialize_connections_target(runtime, value: object) -> dict[str, object]:
    materialized = runtime._object_strand(
        runtime.connections, value, "Connections target"
    )
    if materialized.get("target") != "connections":
        raise RobaLoomConnectionsError(
            "ROBA Connections target must be exactly 'connections'"
        )
    connection = runtime.materialize_connection(
        {key: item for key, item in materialized.items() if key != "target"}
    )
    if runtime._connection_kind(connection) not in {"direct_context", "instance"}:
        raise RobaLoomConnectionsError(
            "ROBA Connections target requires a token-based direct connection"
        )
    return {**connection, "target": "connections"}


def materialize_connection_token(runtime, value: object) -> dict[str, object]:
    record = runtime._object_strand(
        runtime.connection_token_record, value, "public token record"
    )
    runtime._validate_principal_record(record, "token")
    return record


def materialize_connection_socket(runtime, value: object) -> dict[str, object]:
    target = runtime._object_strand(
        runtime.connection_socket_target, value, "socket connection target"
    )
    record = runtime._object_strand(
        runtime.connection_socket_record,
        target.get("record"),
        "public socket record",
    )
    runtime._validate_principal_record(record, "socket")
    connection = runtime.materialize_connection(target.get("connection"))
    expected_kind = (
        "socket_instance" if "instance_id" in connection else "socket_context"
    )
    if runtime._connection_kind(connection) != expected_kind:
        raise RobaLoomConnectionsError(
            "ROBA socket target must contain a tokenless connection"
        )
    if connection["context_locator"] != record["locator"]:
        raise RobaLoomConnectionsError(
            "ROBA socket target locator does not match its public record"
        )
    return {"record": record, "connection": connection}


def materialize_connection_token_create_request(
    runtime,
    value: object,
) -> dict[str, object]:
    return runtime._materialize_connection_create_request(value, "token")


def materialize_connection_socket_create_request(
    runtime,
    value: object,
) -> dict[str, object]:
    return runtime._materialize_connection_create_request(value, "socket")


def discover_connections(runtime, value: object) -> list[dict[str, object]]:
    target = runtime.materialize_connections_target(value)
    parent = runtime._without_target(target)
    resource = runtime._connection_resource(parent)
    access = runtime._connection_access(parent)
    timeout = _metadata_number(parent, "timeout")

    token_values = runtime.roba_token.require("list")(
        context_access=access,
        timeout=timeout,
    )
    socket_values = runtime.roba_socket.require("list")(
        context_access=access,
        timeout=timeout,
    )
    if not isinstance(token_values, list):
        raise RobaLoomConnectionsError(
            "ROBA token inventory must be a list"
        )
    if not isinstance(socket_values, list):
        raise RobaLoomConnectionsError(
            "ROBA socket inventory must be a list"
        )

    tokens = [
        runtime.materialize_connection_token(item)
        for item in token_values
        if runtime._principal_matches_resource(item, resource)
    ]
    sockets = [
        runtime._materialize_socket_inventory(parent, item)
        for item in socket_values
        if runtime._principal_matches_resource(item, resource)
    ]
    tokens.sort(key=lambda item: item["id"])
    sockets.sort(key=lambda item: item["record"]["id"])

    references = [
        runtime._reference(
            "token",
            f"Inspect public ROBA token {_metadata_string(item, 'id')}.",
            item,
        )
        for item in tokens
    ]
    references.extend(
        runtime._reference(
            "socket",
            "Use public ROBA capability socket "
            f"{_metadata_string(item['record'], 'id')}.",
            item,
        )
        for item in sockets
    )
    form = {
        **parent,
        "connection_id": "",
        "name": "",
        "read": False,
        "write": False,
        "manage": False,
        "grant": False,
    }
    references.append(
        runtime._reference(
            "create_token",
            "Create one target-bound ROBA token connection.",
            runtime._object_strand(
                runtime.connection_create_request, form, "token create form"
            ),
        )
    )
    references.append(
        runtime._reference(
            "create_socket",
            "Create one target-bound ROBA socket connection.",
            runtime._object_strand(
                runtime.connection_create_request, form, "socket create form"
            ),
        )
    )
    return references


def _materialize_connection_create_request(
    runtime,
    value: object,
    principal_type: str,
) -> dict[str, object]:
    mapping = _string_mapping(value, f"ROBA {principal_type} create request")
    fields = frozenset(mapping)
    if principal_type == "token":
        strands = {
            _CONTEXT_CONNECTION_CREATE_FIELDS: (
                runtime.connection_token_context_create_request
            ),
            _INSTANCE_CONNECTION_CREATE_FIELDS: (
                runtime.connection_token_instance_create_request
            ),
        }
    elif principal_type == "socket":
        strands = {
            _CONTEXT_CONNECTION_CREATE_FIELDS: (
                runtime.connection_socket_context_create_request
            ),
            _INSTANCE_CONNECTION_CREATE_FIELDS: (
                runtime.connection_socket_instance_create_request
            ),
        }
    else:
        raise RobaLoomConnectionsError(
            "unsupported ROBA connection principal type"
        )
    strand = strands.get(fields)
    if strand is None:
        raise RobaLoomConnectionsError(
            f"ROBA {principal_type} create request does not match an exact variant"
        )
    request = runtime._object_strand(
        strand,
        mapping,
        f"{principal_type} create request",
    )
    parent = runtime.materialize_connection(runtime._request_connection(request))
    if runtime._connection_kind(parent) not in {"direct_context", "instance"}:
        raise RobaLoomConnectionsError(
            "ROBA connection create requires a token-based direct parent"
        )
    _non_empty_string(
        request, "connection_id", f"ROBA {principal_type} create request"
    )
    _optional_string(request, "name")
    runtime._connection_create_capabilities(request)
    return request


def _connection_resource(connection: Mapping[str, object]) -> str:
    if "instance_id" in connection:
        return f"instance:{_metadata_string(connection, 'instance_id')}"
    return "context"


def _principal_matches_resource(value: object, resource: str) -> bool:
    if not isinstance(value, Mapping) or value.get("owner") is not False:
        return False
    access = value.get("access")
    return isinstance(access, Mapping) and resource in access


def _materialize_socket_inventory(
    runtime,
    parent: Mapping[str, object],
    value: object,
) -> dict[str, object]:
    record = runtime._object_strand(
        runtime.connection_socket_record, value, "public socket record"
    )
    runtime._validate_principal_record(record, "socket")
    connection_value = {
        "context_id": parent["context_id"],
        "context_locator": record["locator"],
        "timeout": parent["timeout"],
    }
    if "instance_id" in parent:
        connection_value["instance_id"] = parent["instance_id"]
    return runtime.materialize_connection_socket(
        {"record": record, "connection": connection_value}
    )


def _connection_create_capabilities(
    runtime,
    request: Mapping[str, object],
) -> tuple[str, dict[str, list[str]]]:
    resource = runtime._connection_resource(request)
    capabilities: dict[str, list[str]] = {}
    selected = False
    for capability in ("read", "write", "manage", "grant"):
        enabled = request.get(capability)
        if type(enabled) is not bool:
            raise RobaLoomConnectionsError(
                "ROBA connection create capabilities must be booleans"
            )
        capabilities[capability] = [resource] if enabled else []
        selected = selected or enabled
    if not selected:
        raise RobaLoomConnectionsError(
            "ROBA connection create requires at least one capability"
        )
    return resource, capabilities


def _validate_created_principal(
    record: Mapping[str, object],
    request: Mapping[str, object],
    resource: str,
) -> None:
    if record.get("id") != request.get("connection_id"):
        raise RobaLoomDelegationError(
            "native ROBA principal create returned a different id"
        )
    expected = [
        capability
        for capability in ("grant", "manage", "read", "write")
        if request.get(capability) is True
    ]
    access = record.get("access")
    if access != {resource: expected}:
        raise RobaLoomDelegationError(
            "native ROBA principal create returned different target capabilities"
        )


def _validate_principal_record(
    record: Mapping[str, object],
    principal_type: str,
) -> None:
    if record.get("type") != principal_type or record.get("owner") is not False:
        raise RobaLoomConnectionsError(
            f"ROBA {principal_type} inventory requires a non-owner public record"
        )
    _non_empty_string(record, "id", f"ROBA public {principal_type} record")
    _non_empty_string(record, "name", f"ROBA public {principal_type} record")
    _non_empty_string(record, "created_at", f"ROBA public {principal_type} record")
    _non_empty_string(record, "updated_at", f"ROBA public {principal_type} record")
    access = record.get("access")
    if not isinstance(access, Mapping):
        raise RobaLoomConnectionsError(
            f"ROBA public {principal_type} access must be a mapping"
        )
    for resource, capabilities in access.items():
        if (
            not isinstance(resource, str)
            or not resource
            or not isinstance(capabilities, list)
            or any(
                capability not in {"read", "write", "manage", "grant"}
                for capability in capabilities
            )
        ):
            raise RobaLoomConnectionsError(
                f"ROBA public {principal_type} access is invalid"
            )
    if principal_type == "socket":
        locator = parse_context_locator(
            _non_empty_string(record, "locator", "ROBA public socket record")
        )
        if locator.scheme != "unix":
            raise RobaLoomConnectionsError(
                "ROBA public socket locator must be direct unix"
            )
        _non_empty_string(record, "socket", "ROBA public socket record")


def _connection_effect(
    runtime,
    field: str,
    request: Mapping[str, object],
) -> dict[str, object]:
    result = runtime.connection_operations.require("execute")(
        {field: dict(request)}
    )
    if not isinstance(result, Mapping) or set(result) != {field}:
        raise RobaLoomDelegationError(
            "ROBA connection operation must return exactly its selected field"
        )
    return runtime.materialize_connection(result[field])
