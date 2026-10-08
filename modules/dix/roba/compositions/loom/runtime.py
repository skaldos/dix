from __future__ import annotations

from collections.abc import Callable, Mapping

from roba import parse_context_locator

from .runtime_support import connection as connection_support
from .runtime_support import daemon as daemon_support
from .runtime_support.connection import (
    _CAPABILITY_FIELD_ORDER,
    _CONTEXT_CONNECTION_CREATE_FIELDS,
    _CONTEXT_CREATE_FIELDS,
    _CONTEXT_DATA_READ_FIELDS,
    _CONTEXT_DATA_WRITE_FIELDS,
    _CONTROL_CONTEXT_FIELDS,
    _DIRECT_CONTEXT_FIELDS,
    _INSTANCE_CONNECTION_CREATE_FIELDS,
    _INSTANCE_CREATE_FIELDS,
    _INSTANCE_DATA_READ_FIELDS,
    _INSTANCE_DATA_WRITE_FIELDS,
    _INSTANCE_FIELDS,
    _SOCKET_CONTEXT_DATA_READ_FIELDS,
    _SOCKET_CONTEXT_DATA_WRITE_FIELDS,
    _SOCKET_CONTEXT_FIELDS,
    _SOCKET_INSTANCE_CREATE_FIELDS,
    _SOCKET_INSTANCE_DATA_READ_FIELDS,
    _SOCKET_INSTANCE_DATA_WRITE_FIELDS,
    _SOCKET_INSTANCE_FIELDS,
)
from .runtime_support.shared import (
    Api,
    DaemonLoomStateError,
    RobaLoomConnectionError,
    RobaLoomConnectionsError,
    RobaLoomDataDiscoveryError,
    RobaLoomDataTargetError,
    RobaLoomDelegationError,
    RobaLoomStoreDiscoveryError,
    RobaLoomStoreTargetError,
    RobaLoomTargetDispatchError,
    RobaLoomTargetError,
    _data_key,
    _environment,
    _metadata_number,
    _metadata_string,
    _non_empty_string,
    _optional_string,
    _references,
    _string_mapping,
    _validate_deleted,
)

__all__ = [
    "DaemonLoomStateError",
    "RobaLoomConnectionError",
    "RobaLoomConnectionsError",
    "RobaLoomDataDiscoveryError",
    "RobaLoomDataTargetError",
    "RobaLoomDelegationError",
    "RobaLoomStoreDiscoveryError",
    "RobaLoomStoreTargetError",
    "RobaLoomTargetDispatchError",
    "RobaLoomTargetError",
    "Runtime",
]


class Runtime:
    """Expose one sparse recursive Connection, daemon and Store ROBA Loom."""

    def __init__(
        self,
        *,
        context: object,
        config: Mapping[str, object],
        capability_connection: Api,
        connect: Api,
        connection: Api,
        connection_create_request: Api,
        connection_operations: Api,
        connection_socket_context_create_request: Api,
        connection_socket_instance_create_request: Api,
        connection_socket_record: Api,
        connection_socket_target: Api,
        connection_token_context_create_request: Api,
        connection_token_instance_create_request: Api,
        connection_token_record: Api,
        connections: Api,
        context_create_request: Api,
        context_delete_request: Api,
        control_context_connection: Api,
        create: Api,
        data: Api,
        data_context_delete_request: Api,
        data_context_list_request: Api,
        data_context_read_request: Api,
        data_context_write_request: Api,
        data_instance_delete_request: Api,
        data_instance_list_request: Api,
        data_instance_read_request: Api,
        data_instance_write_request: Api,
        data_socket_context_delete_request: Api,
        data_socket_context_list_request: Api,
        data_socket_context_read_request: Api,
        data_socket_context_write_request: Api,
        data_socket_instance_delete_request: Api,
        data_socket_instance_list_request: Api,
        data_socket_instance_read_request: Api,
        data_socket_instance_write_request: Api,
        data_deleted: Api,
        data_keys: Api,
        data_operations: Api,
        data_request: Api,
        data_target: Api,
        data_value: Api,
        daemon: Api,
        daemon_config: Api,
        daemon_status: Api,
        daemon_target: Api,
        delete: Api,
        direct_context_connection: Api,
        instance_connection: Api,
        instance_create_request: Api,
        instance_delete_request: Api,
        loom: Api,
        object_reference: Api,
        operations: Api,
        roba_context: Api,
        roba_context_access: Api,
        roba_data: Api,
        roba_daemon: Api,
        roba_instance: Api,
        roba_socket: Api,
        roba_token: Api,
        routing: Api,
        socket_context_connection: Api,
        socket_instance_connection: Api,
        socket_instance_create_request: Api,
        socket_instance_delete_request: Api,
        store: Api,
        store_operations: Api,
        store_target: Api,
        target: Api,
    ) -> None:
        self.capability_connection = capability_connection
        self.connection_create_request = connection_create_request
        self.connection_operations = connection_operations
        self.connection_socket_context_create_request = (
            connection_socket_context_create_request
        )
        self.connection_socket_instance_create_request = (
            connection_socket_instance_create_request
        )
        self.connection_socket_record = connection_socket_record
        self.connection_socket_target = connection_socket_target
        self.connection_token_context_create_request = (
            connection_token_context_create_request
        )
        self.connection_token_instance_create_request = (
            connection_token_instance_create_request
        )
        self.connection_token_record = connection_token_record
        self.connections = connections
        self.context_create_request = context_create_request
        self.context_delete_request = context_delete_request
        self.control_context_connection = control_context_connection
        self.data_context_delete_request = data_context_delete_request
        self.data_context_list_request = data_context_list_request
        self.data_context_read_request = data_context_read_request
        self.data_context_write_request = data_context_write_request
        self.data_deleted = data_deleted
        self.data_instance_delete_request = data_instance_delete_request
        self.data_instance_list_request = data_instance_list_request
        self.data_instance_read_request = data_instance_read_request
        self.data_instance_write_request = data_instance_write_request
        self.data_socket_context_delete_request = data_socket_context_delete_request
        self.data_socket_context_list_request = data_socket_context_list_request
        self.data_socket_context_read_request = data_socket_context_read_request
        self.data_socket_context_write_request = data_socket_context_write_request
        self.data_socket_instance_delete_request = data_socket_instance_delete_request
        self.data_socket_instance_list_request = data_socket_instance_list_request
        self.data_socket_instance_read_request = data_socket_instance_read_request
        self.data_socket_instance_write_request = data_socket_instance_write_request
        self.data_keys = data_keys
        self.data_operations = data_operations
        self.data_target = data_target
        self.data_value = data_value
        self.daemon_config = daemon_config
        self.daemon_status = daemon_status
        self.daemon_target = daemon_target
        self.direct_context_connection = direct_context_connection
        self.instance_connection = instance_connection
        self.instance_create_request = instance_create_request
        self.instance_delete_request = instance_delete_request
        self.loom = loom
        self.object_reference = object_reference
        self.operations = operations
        self.roba_context = roba_context
        self.roba_context_access = roba_context_access
        self.roba_data = roba_data
        self.roba_daemon = roba_daemon
        self.roba_instance = roba_instance
        self.roba_socket = roba_socket
        self.roba_token = roba_token
        self.routing = routing
        self.socket_context_connection = socket_context_connection
        self.socket_instance_connection = socket_instance_connection
        self.socket_instance_create_request = socket_instance_create_request
        self.socket_instance_delete_request = socket_instance_delete_request
        self.store_operations = store_operations
        self.store_target = store_target
        self.target = target

    def execute(
        self,
        value: object,
        object_id: str | None = None,
    ) -> list[dict[str, object]]:
        if object_id is None:
            config = self._request(value)
            return self._validated_references(self._loom(config))
        if object_id == "connection":
            connection = self.materialize_connection(value)
            kind = self._connection_kind(connection)
            references: list[dict[str, object]] = []
            if kind in {"basic", "capability"}:
                references.extend(
                    self._validated_references(self._loom(connection, object_id))
                )
            if kind != "basic":
                requested = {"store": connection, "data": connection}
                if kind in {"direct_context", "instance"}:
                    requested["connections"] = connection
                routed = self.routing.require("execute")(requested)
                if not isinstance(routed, Mapping) or set(routed) != set(requested):
                    raise RobaLoomDelegationError(
                        "ROBA Loom routing must return exactly the selected targets"
                    )
                references.append(
                    self._reference(
                        "store",
                        "Use the Store scope carried by this ROBA connection.",
                        routed["store"],
                    )
                )
                references.append(
                    self._reference(
                        "data",
                        "Use the Data scope carried by this ROBA connection.",
                        routed["data"],
                    )
                )
                if "connections" in routed:
                    references.append(
                        self._reference(
                            "connections",
                            "Use target-bound access principals for this ROBA connection.",
                            routed["connections"],
                        )
                    )
            return references
        if object_id == "daemon":
            daemon_target = self.materialize_daemon_target(value)
            references = self._validated_references(
                self._loom(daemon_target, object_id)
            )
            return [item for item in references if item["object_id"] == "connect"]
        if object_id == "store":
            store_target = self.materialize_store_target(value)
            references = self._validated_references(
                self._loom(store_target, object_id)
            )
            return [item for item in references if item["object_id"] == "connect"]
        if object_id == "data":
            data_target = self.materialize_data_target(value)
            references = self._validated_references(
                self._loom(data_target, object_id)
            )
            return [item for item in references if item["object_id"] == "connect"]
        if object_id == "connections":
            connections_target = self.materialize_connections_target(value)
            references = self._validated_references(
                self._loom(connections_target, object_id)
            )
            return [item for item in references if item["object_id"] == "connect"]
        if object_id == "connect":
            target = self._materialize_target(value)
            if target["target"] == "daemon":
                return self._daemon_offers(target)
            if target["target"] == "store":
                return self._store_offers(target)
            if target["target"] == "connections":
                return self.discover_connections(target)
            return self.discover_data(target)
        if object_id == "token":
            self.materialize_connection_token(value)
            return []
        if object_id == "socket":
            socket_target = self.materialize_connection_socket(value)
            return [
                self._reference(
                    "connection",
                    "Use the selected ROBA capability socket connection.",
                    socket_target["connection"],
                )
            ]
        if object_id in {"create_token", "create_socket"}:
            materializer = (
                self.materialize_connection_token_create_request
                if object_id == "create_token"
                else self.materialize_connection_socket_create_request
            )
            request = materializer(value)
            scope = "instance" if "instance_id" in request else "context"
            principal = "token" if object_id == "create_token" else "socket"
            connection = self._connection_effect(
                f"{scope}_{principal}_create",
                request,
            )
            return [
                self._reference(
                    "connection",
                    f"Use the newly created target-bound ROBA {principal} connection.",
                    connection,
                )
            ]
        if object_id == "create":
            request = self._materialize_create_request(value)
            fields = frozenset(request)
            if fields == _CONTEXT_CREATE_FIELDS:
                field = "context_create"
            elif fields == _INSTANCE_CREATE_FIELDS:
                field = "instance_create"
            else:
                field = "socket_instance_create"
            connection = self._store_effect(field, request)
            return [
                self._reference(
                    "connection",
                    "Use the newly created native ROBA Store.",
                    connection,
                )
            ]
        if object_id == "delete":
            request = self._materialize_delete_request(value)
            if frozenset(request) in {
                _CONTEXT_DATA_READ_FIELDS,
                _INSTANCE_DATA_READ_FIELDS,
                _SOCKET_CONTEXT_DATA_READ_FIELDS,
                _SOCKET_INSTANCE_DATA_READ_FIELDS,
            }:
                deleted = self._data_effect("delete", request)
                return [
                    self._reference(
                        "deleted",
                        "Inspect the deleted ROBA Data key.",
                        self.materialize_data_deleted(deleted),
                    )
                ]
            fields = frozenset(request)
            if fields == _CONTROL_CONTEXT_FIELDS:
                field = "context_delete"
            elif fields == _INSTANCE_FIELDS:
                field = "instance_delete"
            else:
                field = "socket_instance_delete"
            connection = self._store_effect(field, request)
            return [
                self._reference(
                    "connection",
                    "Use the surviving parent ROBA Store.",
                    connection,
                )
            ]
        if object_id == "list":
            request = self.materialize_data_list_request(value)
            keys = self._data_effect("list", request)
            return [
                self._reference(
                    "keys",
                    "Inspect the visible ROBA Data keys.",
                    self.materialize_data_keys(keys),
                )
            ]
        if object_id == "read":
            request = self.materialize_data_read_request(value)
            result = self._data_effect("read", request)
            return [
                self._reference(
                    "value",
                    "Inspect the selected ROBA Data value.",
                    self.materialize_data_value(result),
                )
            ]
        if object_id == "write":
            request = self.materialize_data_write_request(value)
            result = self._data_effect("write", request)
            return [
                self._reference(
                    "value",
                    "Inspect the selected ROBA Data value.",
                    self.materialize_data_value(result),
                )
            ]
        if object_id in {"start", "status", "stop"}:
            request = self._request(value)
            running = self._running(request)
            if object_id == "start" and running:
                raise DaemonLoomStateError(
                    "ROBA daemon start selection is stale: daemon is active"
                )
            if object_id in {"status", "stop"} and not running:
                raise DaemonLoomStateError(
                    f"ROBA daemon {object_id} selection is stale: daemon is stopped"
                )
            return self._validated_references(self._loom(request, object_id))
        if object_id == "daemon_status":
            self.materialize_status(value)
        return self._validated_references(self._loom(value, object_id))

    def handle_daemon(self, value: object) -> dict[str, object]:
        return daemon_support.handle_daemon(self, value)

    def handle_store(self, value: object) -> dict[str, object]:
        connection = self.materialize_connection(value)
        if self._connection_kind(connection) == "basic":
            raise RobaLoomStoreTargetError(
                "ROBA Store target requires Control or direct Context authority"
            )
        return self.materialize_store_target({**connection, "target": "store"})

    def handle_data(self, value: object) -> dict[str, object]:
        connection = self.materialize_connection(value)
        if self._connection_kind(connection) == "basic":
            raise RobaLoomDataTargetError(
                "ROBA Data target requires Control or direct Context authority"
            )
        return self.materialize_data_target({**connection, "target": "data"})

    def handle_connections(self, value: object) -> dict[str, object]:
        connection = self.materialize_connection(value)
        if self._connection_kind(connection) not in {"direct_context", "instance"}:
            raise RobaLoomConnectionsError(
                "ROBA Connections target requires a token-based direct connection"
            )
        return self.materialize_connections_target(
            {**connection, "target": "connections"}
        )

    def handle_create_token(self, value: object) -> dict[str, object]:
        request = self.materialize_connection_token_create_request(value)
        resource, capabilities = self._connection_create_capabilities(request)
        created = self.roba_token.require("create")(
            context_access=self._connection_access(request),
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
        record = self.materialize_connection_token(
            {key: item for key, item in created.items() if key != "token"}
        )
        self._validate_created_principal(record, request, resource)
        connection = {
            **self._context_parent(request),
            "token": secret,
        }
        if "instance_id" in request:
            connection["instance_id"] = request["instance_id"]
        return self.materialize_connection(connection)

    def handle_create_socket(self, value: object) -> dict[str, object]:
        request = self.materialize_connection_socket_create_request(value)
        resource, capabilities = self._connection_create_capabilities(request)
        created = self.roba_socket.require("create")(
            context_access=self._connection_access(request),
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
        record = self._object_strand(
            self.connection_socket_record, created, "public socket create result"
        )
        self._validate_principal_record(record, "socket")
        self._validate_created_principal(record, request, resource)
        connection = {
            "context_id": request["context_id"],
            "context_locator": record["locator"],
            "timeout": request["timeout"],
        }
        if "instance_id" in request:
            connection["instance_id"] = request["instance_id"]
        return self.materialize_connection(connection)

    def handle_data_list(self, value: object) -> list[str]:
        request = self.materialize_data_list_request(value)
        keys = self.roba_data.require("keys")(
            access=self._data_access(request),
            instance_id=self._data_instance_id(request),
            timeout=_metadata_number(request, "timeout"),
        )
        return self.materialize_data_keys(keys)

    def handle_data_read(self, value: object) -> object:
        request = self.materialize_data_read_request(value)
        key = _data_key(request)
        return self.roba_data.require("get")(
            access=self._data_access(request),
            key=key,
            instance_id=self._data_instance_id(request),
            timeout=_metadata_number(request, "timeout"),
        )

    def handle_data_write(self, value: object) -> object:
        request = self.materialize_data_write_request(value)
        key = _data_key(request)
        result = self.roba_data.require("set")(
            access=self._data_access(request),
            key=key,
            value=request["value"],
            instance_id=self._data_instance_id(request),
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

    def handle_data_delete(self, value: object) -> str:
        request = self.materialize_data_delete_request(value)
        key = _data_key(request)
        result = self.roba_data.require("delete")(
            access=self._data_access(request),
            key=key,
            instance_id=self._data_instance_id(request),
            timeout=_metadata_number(request, "timeout"),
        )
        if not isinstance(result, Mapping) or result.get("deleted") != key:
            raise RobaLoomDelegationError(
                "native ROBA Data delete must confirm the selected key"
            )
        return key

    def handle_start(self, value: object) -> dict[str, object]:
        return daemon_support.handle_start(self, value)

    def handle_status(self, value: object) -> dict[str, object]:
        return daemon_support.handle_status(self, value)

    def handle_stop(self, value: object) -> dict[str, object]:
        return daemon_support.handle_stop(self, value)

    def handle_context_create(self, value: object) -> dict[str, object]:
        request = self.materialize_context_create_request(value)
        created = self.roba_context.require("native_create")(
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
        return self.materialize_connection(
            {
                "context_id": context_id,
                "context_locator": f"unix:{_metadata_string(created, 'socket')}",
                "token": _metadata_string(created, "owner_token"),
                "timeout": request["timeout"],
            }
        )

    def handle_context_delete(self, value: object) -> dict[str, object]:
        request = self.materialize_context_delete_request(value)
        deleted = self.roba_context.require("native_delete")(
            control_locator=f"unix:{_metadata_string(request, 'control_socket')}",
            control_token=_metadata_string(request, "control_token"),
            context_id=_metadata_string(request, "context_id"),
            environment=_environment(request),
            timeout=_metadata_number(request, "timeout"),
        )
        _validate_deleted(deleted, _metadata_string(request, "context_id"), "Context")
        return self.materialize_connection(
            {field: request[field] for field in _CAPABILITY_FIELD_ORDER}
        )

    def handle_instance_create(self, value: object) -> dict[str, object]:
        request = self.materialize_instance_create_request(value)
        created = self.roba_instance.require("create")(
            context_access=self._connection_access(request),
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
        return self.materialize_connection({**self._context_parent(request), "instance_id": instance_id})

    def handle_instance_delete(self, value: object) -> dict[str, object]:
        request = self.materialize_instance_delete_request(value)
        deleted = self.roba_instance.require("delete")(
            context_access=self._connection_access(request),
            instance_id=_metadata_string(request, "instance_id"),
            timeout=_metadata_number(request, "timeout"),
        )
        _validate_deleted(deleted, _metadata_string(request, "instance_id"), "Instance")
        return self.materialize_connection(self._context_parent(request))

    def materialize_connection(self, value: object) -> dict[str, object]:
        return connection_support.materialize_connection(self, value)

    def materialize_daemon_target(self, value: object) -> dict[str, object]:
        return daemon_support.materialize_daemon_target(self, value)

    def materialize_store_target(self, value: object) -> dict[str, object]:
        materialized = self._object_strand(self.store_target, value, "Store target")
        if materialized.get("target") != "store":
            raise RobaLoomStoreTargetError(
                "ROBA Store target must be exactly 'store'"
            )
        connection = self.materialize_connection(
            {key: item for key, item in materialized.items() if key != "target"}
        )
        if self._connection_kind(connection) == "basic":
            raise RobaLoomStoreTargetError(
                "ROBA Store target requires Control or direct Context authority"
            )
        return {**connection, "target": "store"}

    def materialize_data_target(self, value: object) -> dict[str, object]:
        materialized = self._object_strand(self.data_target, value, "Data target")
        if materialized.get("target") != "data":
            raise RobaLoomDataTargetError(
                "ROBA Data target must be exactly 'data'"
            )
        connection = self.materialize_connection(
            {key: item for key, item in materialized.items() if key != "target"}
        )
        if self._connection_kind(connection) == "basic":
            raise RobaLoomDataTargetError(
                "ROBA Data target requires Control or direct Context authority"
            )
        return {**connection, "target": "data"}

    def materialize_connections_target(self, value: object) -> dict[str, object]:
        materialized = self._object_strand(
            self.connections, value, "Connections target"
        )
        if materialized.get("target") != "connections":
            raise RobaLoomConnectionsError(
                "ROBA Connections target must be exactly 'connections'"
            )
        connection = self.materialize_connection(
            {key: item for key, item in materialized.items() if key != "target"}
        )
        if self._connection_kind(connection) not in {"direct_context", "instance"}:
            raise RobaLoomConnectionsError(
                "ROBA Connections target requires a token-based direct connection"
            )
        return {**connection, "target": "connections"}

    def materialize_connection_token(self, value: object) -> dict[str, object]:
        record = self._object_strand(
            self.connection_token_record, value, "public token record"
        )
        self._validate_principal_record(record, "token")
        return record

    def materialize_connection_socket(self, value: object) -> dict[str, object]:
        target = self._object_strand(
            self.connection_socket_target, value, "socket connection target"
        )
        record = self._object_strand(
            self.connection_socket_record,
            target.get("record"),
            "public socket record",
        )
        self._validate_principal_record(record, "socket")
        connection = self.materialize_connection(target.get("connection"))
        expected_kind = (
            "socket_instance" if "instance_id" in connection else "socket_context"
        )
        if self._connection_kind(connection) != expected_kind:
            raise RobaLoomConnectionsError(
                "ROBA socket target must contain a tokenless connection"
            )
        if connection["context_locator"] != record["locator"]:
            raise RobaLoomConnectionsError(
                "ROBA socket target locator does not match its public record"
            )
        return {"record": record, "connection": connection}

    def materialize_connection_token_create_request(
        self,
        value: object,
    ) -> dict[str, object]:
        return self._materialize_connection_create_request(value, "token")

    def materialize_connection_socket_create_request(
        self,
        value: object,
    ) -> dict[str, object]:
        return self._materialize_connection_create_request(value, "socket")

    def materialize_data_list_request(self, value: object) -> dict[str, object]:
        return self._materialize_data_request(value, "list")

    def materialize_data_read_request(self, value: object) -> dict[str, object]:
        return self._materialize_data_request(value, "read")

    def materialize_data_write_request(self, value: object) -> dict[str, object]:
        return self._materialize_data_request(value, "write")

    def materialize_data_delete_request(self, value: object) -> dict[str, object]:
        return self._materialize_data_request(value, "delete")

    def materialize_data_keys(self, value: object) -> list[str]:
        result = self.data_keys.require("execute")(value)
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

    def materialize_data_value(self, value: object) -> object:
        return self.data_value.require("execute")(value)

    def materialize_data_deleted(self, value: object) -> str:
        result = self.data_deleted.require("execute")(value)
        if not isinstance(result, str) or not result:
            raise RobaLoomDataDiscoveryError(
                "ROBA deleted Data key must be a non-empty string"
            )
        return result

    def materialize_context_create_request(self, value: object) -> dict[str, object]:
        request = self._object_strand(
            self.context_create_request, value, "Context create request"
        )
        parent = self.materialize_connection(
            {field: request[field] for field in _CAPABILITY_FIELD_ORDER}
        )
        if self._connection_kind(parent) != "capability":
            raise RobaLoomStoreTargetError(
                "Context create requires a daemon capability parent"
            )
        return {
            **parent,
            "context_id": request["context_id"],
            "name": request["name"],
        }

    def materialize_instance_create_request(self, value: object) -> dict[str, object]:
        mapping = _string_mapping(value, "ROBA Instance create request")
        fields = frozenset(mapping)
        strands = {
            _INSTANCE_CREATE_FIELDS: self.instance_create_request,
            _SOCKET_INSTANCE_CREATE_FIELDS: self.socket_instance_create_request,
        }
        strand = strands.get(fields)
        if strand is None:
            raise RobaLoomStoreTargetError(
                "ROBA Instance create request does not match an exact variant"
            )
        request = self._object_strand(strand, mapping, "Instance create request")
        parent = self.materialize_connection(self._context_parent(request))
        if self._connection_kind(parent) not in {"direct_context", "socket_context"}:
            raise RobaLoomStoreTargetError(
                "Instance create requires a direct Context parent"
            )
        return {
            **parent,
            "instance_id": request["instance_id"],
            "name": request["name"],
            "state": request["state"],
        }

    def materialize_context_delete_request(self, value: object) -> dict[str, object]:
        request = self._object_strand(
            self.context_delete_request, value, "Context delete request"
        )
        connection = self.materialize_connection(request)
        if self._connection_kind(connection) != "control_context":
            raise RobaLoomStoreTargetError(
                "Context delete requires a control-scoped Context connection"
            )
        return connection

    def materialize_instance_delete_request(self, value: object) -> dict[str, object]:
        mapping = _string_mapping(value, "ROBA Instance delete request")
        strands = {
            _INSTANCE_FIELDS: self.instance_delete_request,
            _SOCKET_INSTANCE_FIELDS: self.socket_instance_delete_request,
        }
        strand = strands.get(frozenset(mapping))
        if strand is None:
            raise RobaLoomStoreTargetError(
                "ROBA Instance delete request does not match an exact variant"
            )
        request = self._object_strand(strand, mapping, "Instance delete request")
        connection = self.materialize_connection(request)
        if self._connection_kind(connection) not in {"instance", "socket_instance"}:
            raise RobaLoomStoreTargetError(
                "Instance delete requires an Instance connection"
            )
        return connection

    def discover_contexts(self, value: object) -> list[dict[str, object]]:
        target = self.materialize_store_target(value)
        if self._connection_kind(self._without_target(target)) != "capability":
            raise RobaLoomStoreTargetError(
                "Context discovery requires a daemon capability connection"
            )
        projected = [
            self._project_control_context(target, item)
            for item in self._contexts(target)
        ]
        projected.sort(key=lambda item: item["context_id"])
        references = [
            self._reference(
                "connection",
                f"Use ROBA Context Store {_metadata_string(item, 'context_id')}.",
                item,
            )
            for item in projected
        ]
        request = self.materialize_context_create_request(
            {
                **{field: target[field] for field in _CAPABILITY_FIELD_ORDER},
                "context_id": "",
                "name": "",
            }
        )
        references.append(
            self._reference(
                "create",
                "Create one native ROBA Context Store.",
                request,
            )
        )
        return references

    def discover_instances(self, value: object) -> list[dict[str, object]]:
        target = self.materialize_store_target(value)
        parent = self._without_target(target)
        if self._connection_kind(parent) not in {"direct_context", "socket_context"}:
            raise RobaLoomStoreTargetError(
                "Instance discovery requires a direct Context connection"
            )
        projected = [
            self.materialize_connection(
                {**parent, "instance_id": _metadata_string(item, "id")}
            )
            for item in self._instances(parent)
        ]
        projected.sort(key=lambda item: item["instance_id"])
        references = [
            self._reference(
                "connection",
                f"Use ROBA Instance Store {_metadata_string(item, 'instance_id')}.",
                item,
            )
            for item in projected
        ]
        request = self.materialize_instance_create_request(
            {
                **parent,
                "instance_id": "",
                "name": "",
                "state": {},
            }
        )
        references.append(
            self._reference(
                "create",
                "Create one native ROBA Instance Store.",
                request,
            )
        )
        return references

    def discover_data(self, value: object) -> list[dict[str, object]]:
        target = self.materialize_data_target(value)
        connection = self._without_target(target)
        kind = self._connection_kind(connection)
        if kind == "capability":
            projected = [
                self._project_control_context(target, item)
                for item in self._contexts(target)
            ]
            projected.sort(key=lambda item: item["context_id"])
            return [
                self._reference(
                    "connection",
                    f"Use ROBA Context Data {_metadata_string(item, 'context_id')}.",
                    item,
                )
                for item in projected
            ]
        if kind == "control_context":
            return []

        principal = self._principal(connection)
        references: list[dict[str, object]] = []
        if kind in {"direct_context", "socket_context"}:
            for instance_id in self._data_instance_ids(connection, principal):
                child = self.materialize_connection(
                    {**connection, "instance_id": instance_id}
                )
                references.append(
                    self._reference(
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

        capabilities = self._data_capabilities(principal, resource)
        for object_id in ("list", "read", "write", "delete"):
            required = "read" if object_id in {"list", "read"} else "write"
            if required not in capabilities:
                continue
            request_value: dict[str, object] = dict(connection)
            if object_id in {"read", "write", "delete"}:
                request_value["key"] = ""
            if object_id == "write":
                request_value["value"] = None
            materializer = getattr(self, f"materialize_data_{object_id}_request")
            request = materializer(request_value)
            references.append(
                self._reference(
                    object_id,
                    f"{object_id.capitalize()} ROBA Data in the selected scope.",
                    request,
                )
            )
        return references

    def discover_connections(self, value: object) -> list[dict[str, object]]:
        target = self.materialize_connections_target(value)
        parent = self._without_target(target)
        resource = self._connection_resource(parent)
        access = self._connection_access(parent)
        timeout = _metadata_number(parent, "timeout")

        token_values = self.roba_token.require("list")(
            context_access=access,
            timeout=timeout,
        )
        socket_values = self.roba_socket.require("list")(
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
            self.materialize_connection_token(item)
            for item in token_values
            if self._principal_matches_resource(item, resource)
        ]
        sockets = [
            self._materialize_socket_inventory(parent, item)
            for item in socket_values
            if self._principal_matches_resource(item, resource)
        ]
        tokens.sort(key=lambda item: item["id"])
        sockets.sort(key=lambda item: item["record"]["id"])

        references = [
            self._reference(
                "token",
                f"Inspect public ROBA token {_metadata_string(item, 'id')}.",
                item,
            )
            for item in tokens
        ]
        references.extend(
            self._reference(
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
            self._reference(
                "create_token",
                "Create one target-bound ROBA token connection.",
                self._object_strand(
                    self.connection_create_request, form, "token create form"
                ),
            )
        )
        references.append(
            self._reference(
                "create_socket",
                "Create one target-bound ROBA socket connection.",
                self._object_strand(
                    self.connection_create_request, form, "socket create form"
                ),
            )
        )
        return references

    def materialize_status(self, value: object) -> dict[str, object]:
        return daemon_support.materialize_status(self, value)

    def _store_offers(self, target: Mapping[str, object]) -> list[dict[str, object]]:
        store = self.materialize_store_target(target)
        connection = self._without_target(store)
        kind = self._connection_kind(connection)
        if kind == "capability":
            return self.discover_contexts(store)
        if kind in {"direct_context", "socket_context"}:
            return self.discover_instances(store)
        if kind == "control_context":
            request = self.materialize_context_delete_request(connection)
            return [
                self._reference(
                    "delete",
                    f"Delete ROBA Context Store {_metadata_string(request, 'context_id')}.",
                    request,
                )
            ]
        if kind in {"instance", "socket_instance"}:
            request = self.materialize_instance_delete_request(connection)
            return [
                self._reference(
                    "delete",
                    f"Delete ROBA Instance Store {_metadata_string(request, 'instance_id')}.",
                    request,
                )
            ]
        raise RobaLoomStoreTargetError("unsupported ROBA Store connection variant")

    def _daemon_offers(self, target: Mapping[str, object]) -> list[dict[str, object]]:
        return daemon_support._daemon_offers(self, target)

    def _materialize_target(self, value: object) -> dict[str, object]:
        materialized = self._object_strand(self.target, value, "target")
        marker = materialized.get("target")
        if marker == "daemon":
            return self.materialize_daemon_target(materialized)
        if marker == "store":
            return self.materialize_store_target(materialized)
        if marker == "data":
            return self.materialize_data_target(materialized)
        if marker == "connections":
            return self.materialize_connections_target(materialized)
        raise RobaLoomTargetDispatchError("unsupported ROBA target marker")

    def _materialize_create_request(self, value: object) -> dict[str, object]:
        mapping = _string_mapping(value, "ROBA Store create request")
        fields = frozenset(mapping)
        if fields == _CONTEXT_CREATE_FIELDS:
            return self.materialize_context_create_request(mapping)
        if fields in {_INSTANCE_CREATE_FIELDS, _SOCKET_INSTANCE_CREATE_FIELDS}:
            return self.materialize_instance_create_request(mapping)
        raise RobaLoomStoreTargetError(
            "ROBA Store create request does not match an exact variant"
        )

    def _materialize_connection_create_request(
        self,
        value: object,
        principal_type: str,
    ) -> dict[str, object]:
        mapping = _string_mapping(value, f"ROBA {principal_type} create request")
        fields = frozenset(mapping)
        if principal_type == "token":
            strands = {
                _CONTEXT_CONNECTION_CREATE_FIELDS: (
                    self.connection_token_context_create_request
                ),
                _INSTANCE_CONNECTION_CREATE_FIELDS: (
                    self.connection_token_instance_create_request
                ),
            }
        elif principal_type == "socket":
            strands = {
                _CONTEXT_CONNECTION_CREATE_FIELDS: (
                    self.connection_socket_context_create_request
                ),
                _INSTANCE_CONNECTION_CREATE_FIELDS: (
                    self.connection_socket_instance_create_request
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
        request = self._object_strand(
            strand,
            mapping,
            f"{principal_type} create request",
        )
        parent = self.materialize_connection(self._request_connection(request))
        if self._connection_kind(parent) not in {"direct_context", "instance"}:
            raise RobaLoomConnectionsError(
                "ROBA connection create requires a token-based direct parent"
            )
        _non_empty_string(
            request, "connection_id", f"ROBA {principal_type} create request"
        )
        _optional_string(request, "name")
        self._connection_create_capabilities(request)
        return request

    def _materialize_delete_request(self, value: object) -> dict[str, object]:
        mapping = _string_mapping(value, "ROBA Store delete request")
        fields = frozenset(mapping)
        if fields == _CONTROL_CONTEXT_FIELDS:
            return self.materialize_context_delete_request(mapping)
        if fields in {_INSTANCE_FIELDS, _SOCKET_INSTANCE_FIELDS}:
            return self.materialize_instance_delete_request(mapping)
        if fields in {
            _CONTEXT_DATA_READ_FIELDS,
            _INSTANCE_DATA_READ_FIELDS,
            _SOCKET_CONTEXT_DATA_READ_FIELDS,
            _SOCKET_INSTANCE_DATA_READ_FIELDS,
        }:
            return self.materialize_data_delete_request(mapping)
        raise RobaLoomStoreTargetError(
            "ROBA Store delete request does not match an exact variant"
        )

    def _materialize_data_request(
        self,
        value: object,
        operation: str,
    ) -> dict[str, object]:
        mapping = _string_mapping(value, f"ROBA Data {operation} request")
        fields = frozenset(mapping)
        if operation == "list":
            variants = {
                _DIRECT_CONTEXT_FIELDS: self.data_context_list_request,
                _INSTANCE_FIELDS: self.data_instance_list_request,
                _SOCKET_CONTEXT_FIELDS: self.data_socket_context_list_request,
                _SOCKET_INSTANCE_FIELDS: self.data_socket_instance_list_request,
            }
        elif operation in {"read", "delete"}:
            variants = {
                _CONTEXT_DATA_READ_FIELDS: (
                    self.data_context_read_request
                    if operation == "read"
                    else self.data_context_delete_request
                ),
                _INSTANCE_DATA_READ_FIELDS: (
                    self.data_instance_read_request
                    if operation == "read"
                    else self.data_instance_delete_request
                ),
                _SOCKET_CONTEXT_DATA_READ_FIELDS: (
                    self.data_socket_context_read_request
                    if operation == "read"
                    else self.data_socket_context_delete_request
                ),
                _SOCKET_INSTANCE_DATA_READ_FIELDS: (
                    self.data_socket_instance_read_request
                    if operation == "read"
                    else self.data_socket_instance_delete_request
                ),
            }
        elif operation == "write":
            variants = {
                _CONTEXT_DATA_WRITE_FIELDS: self.data_context_write_request,
                _INSTANCE_DATA_WRITE_FIELDS: self.data_instance_write_request,
                _SOCKET_CONTEXT_DATA_WRITE_FIELDS: self.data_socket_context_write_request,
                _SOCKET_INSTANCE_DATA_WRITE_FIELDS: self.data_socket_instance_write_request,
            }
        else:
            raise RobaLoomDataTargetError("unsupported ROBA Data request operation")
        strand = variants.get(fields)
        if strand is None:
            raise RobaLoomDataTargetError(
                f"ROBA Data {operation} request does not match an exact variant"
            )
        request = self._object_strand(strand, mapping, f"Data {operation} request")
        self.materialize_connection(self._request_connection(request))
        return request

    def _data_effect(
        self,
        operation: str,
        request: Mapping[str, object],
    ) -> object:
        scope = "instance" if "instance_id" in request else "context"
        prefix = "socket_" if "token" not in request else ""
        field = f"{prefix}{scope}_{operation}"
        result = self.data_operations.require("execute")({field: dict(request)})
        if not isinstance(result, Mapping) or set(result) != {field}:
            raise RobaLoomDelegationError(
                "ROBA Data operation must return exactly its selected field"
            )
        return result[field]

    @staticmethod
    def _data_access(request: Mapping[str, object]) -> dict[str, object]:
        return {
            "context_locator": _metadata_string(request, "context_locator"),
            "token": Runtime._connection_token(request),
        }

    @staticmethod
    def _data_instance_id(request: Mapping[str, object]) -> str:
        value = request.get("instance_id", "")
        if not isinstance(value, str):
            raise RobaLoomDataTargetError(
                "ROBA Data instance_id must be a string"
            )
        return value

    def _target_config(self, value: Mapping[str, object]) -> dict[str, object]:
        return daemon_support._target_config(self, value)

    def _request(self, value: object) -> dict[str, object]:
        return daemon_support._request(self, value)

    def _configure(self, request: Mapping[str, object]) -> None:
        return daemon_support._configure(self, request)

    def _contexts(self, target: Mapping[str, object]) -> list[dict[str, object]]:
        result = self.roba_context.require("native_list")(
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

    def _instances(self, connection: Mapping[str, object]) -> list[dict[str, object]]:
        result = self.roba_instance.require("list")(
            context_access=self._connection_access(connection),
            timeout=_metadata_number(connection, "timeout"),
        )
        if not isinstance(result, list) or any(
            not isinstance(item, dict) for item in result
        ):
            raise RobaLoomStoreDiscoveryError(
                "ROBA Instance discovery must return metadata mappings"
            )
        return result

    def _principal(self, connection: Mapping[str, object]) -> dict[str, object]:
        result = self.roba_context_access.require("inspect")(
            self._connection_access(connection),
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
        self,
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
                _metadata_string(item, "id") for item in self._instances(connection)
            )
        elif "read" in self._data_capabilities(principal, "context"):
            visible = {
                _metadata_string(item, "id") for item in self._instances(connection)
            }
            explicit.intersection_update(visible)
        return sorted(explicit)

    @staticmethod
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

    @staticmethod
    def _connection_resource(connection: Mapping[str, object]) -> str:
        if "instance_id" in connection:
            return f"instance:{_metadata_string(connection, 'instance_id')}"
        return "context"

    @staticmethod
    def _principal_matches_resource(value: object, resource: str) -> bool:
        if not isinstance(value, Mapping) or value.get("owner") is not False:
            return False
        access = value.get("access")
        return isinstance(access, Mapping) and resource in access

    def _materialize_socket_inventory(
        self,
        parent: Mapping[str, object],
        value: object,
    ) -> dict[str, object]:
        record = self._object_strand(
            self.connection_socket_record, value, "public socket record"
        )
        self._validate_principal_record(record, "socket")
        connection_value = {
            "context_id": parent["context_id"],
            "context_locator": record["locator"],
            "timeout": parent["timeout"],
        }
        if "instance_id" in parent:
            connection_value["instance_id"] = parent["instance_id"]
        return self.materialize_connection_socket(
            {"record": record, "connection": connection_value}
        )

    def _connection_create_capabilities(
        self,
        request: Mapping[str, object],
    ) -> tuple[str, dict[str, list[str]]]:
        resource = self._connection_resource(request)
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

    @staticmethod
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

    @staticmethod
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

    def _project_control_context(
        self,
        target: Mapping[str, object],
        metadata: Mapping[str, object],
    ) -> dict[str, object]:
        socket = _metadata_string(metadata, "socket")
        locator = parse_context_locator(f"unix:{socket}")
        if locator.scheme != "unix":
            raise RobaLoomStoreDiscoveryError(
                "ROBA Control metadata must contain a direct Context socket"
            )
        return self.materialize_connection(
            {
                **{field: target[field] for field in _CAPABILITY_FIELD_ORDER},
                "context_id": _metadata_string(metadata, "id"),
                "context_name": _metadata_string(metadata, "name"),
                "context_locator": str(locator),
                "context_created_at": _metadata_string(metadata, "created_at"),
                "context_updated_at": _metadata_string(metadata, "updated_at"),
            }
        )

    def _validate_connection(self, value: Mapping[str, object], kind: str) -> None:
        return connection_support._validate_connection(self, value, kind)

    @staticmethod
    def _connection_kind(value: Mapping[str, object]) -> str:
        return connection_support._connection_kind(value)

    @staticmethod
    def _without_target(value: Mapping[str, object]) -> dict[str, object]:
        return connection_support._without_target(value)

    @staticmethod
    def _connection_token(value: Mapping[str, object]) -> str | None:
        return connection_support._connection_token(value)

    @classmethod
    def _connection_access(cls, value: Mapping[str, object]) -> dict[str, object]:
        return connection_support._connection_access(cls, value)

    @staticmethod
    def _context_parent(value: Mapping[str, object]) -> dict[str, object]:
        return connection_support._context_parent(value)

    @staticmethod
    def _request_connection(value: Mapping[str, object]) -> dict[str, object]:
        return connection_support._request_connection(value)

    def _reference(
        self,
        object_id: str,
        description: str,
        value: object,
    ) -> dict[str, object]:
        result = self.object_reference.require("execute")(
            {
                "object_id": object_id,
                "description": description,
                "value": value,
            }
        )
        if not isinstance(result, dict) or set(result) != {
            "object_id",
            "description",
            "value",
        }:
            raise RobaLoomDelegationError(
                "ROBA Loom object reference must be a closed mapping"
            )
        return result

    def _object_strand(
        self,
        strand: Api,
        value: object,
        label: str,
    ) -> dict[str, object]:
        result = strand.require("execute")(value)
        if not isinstance(result, dict):
            raise TypeError(f"ROBA {label} Strand must return a dictionary")
        return result

    def _loom(
        self,
        value: object,
        object_id: str | None = None,
    ) -> list[dict[str, object]]:
        return _references(self.loom.require("execute")(value, object_id))

    def _validated_references(
        self,
        references: list[dict[str, object]],
    ) -> list[dict[str, object]]:
        validators: dict[str, Callable[[object], object]] = {
            "connection": self.materialize_connection,
            "daemon": self.materialize_daemon_target,
            "store": self.materialize_store_target,
            "data": self.materialize_data_target,
            "connections": self.materialize_connections_target,
            "connect": self._materialize_target,
            "create": self._materialize_create_request,
            "delete": self._materialize_delete_request,
            "list": self.materialize_data_list_request,
            "read": self.materialize_data_read_request,
            "write": self.materialize_data_write_request,
            "keys": self.materialize_data_keys,
            "value": self.materialize_data_value,
            "deleted": self.materialize_data_deleted,
            "token": self.materialize_connection_token,
            "socket": self.materialize_connection_socket,
            "start": self._request,
            "status": self._request,
            "stop": self._request,
            "daemon_status": self.materialize_status,
        }
        for reference in references:
            validator = validators.get(str(reference["object_id"]))
            if validator is not None:
                validator(reference["value"])
        return references

    def _store_effect(
        self,
        field: str,
        request: Mapping[str, object],
    ) -> dict[str, object]:
        result = self.store_operations.require("execute")({field: dict(request)})
        if not isinstance(result, Mapping) or set(result) != {field}:
            raise RobaLoomDelegationError(
                "ROBA Store operation must return exactly its selected field"
            )
        connection = result[field]
        return self.materialize_connection(connection)

    def _connection_effect(
        self,
        field: str,
        request: Mapping[str, object],
    ) -> dict[str, object]:
        result = self.connection_operations.require("execute")(
            {field: dict(request)}
        )
        if not isinstance(result, Mapping) or set(result) != {field}:
            raise RobaLoomDelegationError(
                "ROBA connection operation must return exactly its selected field"
            )
        return self.materialize_connection(result[field])

    @staticmethod
    def _running(request: Mapping[str, object]) -> bool:
        return daemon_support._running(request)
