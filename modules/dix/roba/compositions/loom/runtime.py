from __future__ import annotations

from collections.abc import Callable, Mapping

from .runtime_support import connection as connection_support
from .runtime_support import connections as connections_support
from .runtime_support import daemon as daemon_support
from .runtime_support import data as data_support
from .runtime_support import store as store_support
from .runtime_support.connection import (
    _CONTEXT_CREATE_FIELDS,
    _CONTEXT_DATA_READ_FIELDS,
    _CONTROL_CONTEXT_FIELDS,
    _INSTANCE_CREATE_FIELDS,
    _INSTANCE_DATA_READ_FIELDS,
    _INSTANCE_FIELDS,
    _SOCKET_CONTEXT_DATA_READ_FIELDS,
    _SOCKET_INSTANCE_DATA_READ_FIELDS,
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
    _references,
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
            connection = self.materialize_connection(value)
            return self._validated_references(self._loom(connection))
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
        return store_support.handle_store(self, value)

    def handle_data(self, value: object) -> dict[str, object]:
        return data_support.handle_data(self, value)

    def handle_connections(self, value: object) -> dict[str, object]:
        return connections_support.handle_connections(self, value)

    def handle_create_token(self, value: object) -> dict[str, object]:
        return connections_support.handle_create_token(self, value)

    def handle_create_socket(self, value: object) -> dict[str, object]:
        return connections_support.handle_create_socket(self, value)

    def handle_data_list(self, value: object) -> list[str]:
        return data_support.handle_data_list(self, value)

    def handle_data_read(self, value: object) -> object:
        return data_support.handle_data_read(self, value)

    def handle_data_write(self, value: object) -> object:
        return data_support.handle_data_write(self, value)

    def handle_data_delete(self, value: object) -> str:
        return data_support.handle_data_delete(self, value)

    def handle_start(self, value: object) -> dict[str, object]:
        return daemon_support.handle_start(self, value)

    def handle_status(self, value: object) -> dict[str, object]:
        return daemon_support.handle_status(self, value)

    def handle_stop(self, value: object) -> dict[str, object]:
        return daemon_support.handle_stop(self, value)

    def handle_context_create(self, value: object) -> dict[str, object]:
        return store_support.handle_context_create(self, value)

    def handle_context_delete(self, value: object) -> dict[str, object]:
        return store_support.handle_context_delete(self, value)

    def handle_instance_create(self, value: object) -> dict[str, object]:
        return store_support.handle_instance_create(self, value)

    def handle_instance_delete(self, value: object) -> dict[str, object]:
        return store_support.handle_instance_delete(self, value)

    def materialize_connection(self, value: object) -> dict[str, object]:
        return connection_support.materialize_connection(self, value)

    def materialize_daemon_target(self, value: object) -> dict[str, object]:
        return daemon_support.materialize_daemon_target(self, value)

    def materialize_store_target(self, value: object) -> dict[str, object]:
        return store_support.materialize_store_target(self, value)

    def materialize_data_target(self, value: object) -> dict[str, object]:
        return data_support.materialize_data_target(self, value)

    def materialize_connections_target(self, value: object) -> dict[str, object]:
        return connections_support.materialize_connections_target(self, value)

    def materialize_connection_token(self, value: object) -> dict[str, object]:
        return connections_support.materialize_connection_token(self, value)

    def materialize_connection_socket(self, value: object) -> dict[str, object]:
        return connections_support.materialize_connection_socket(self, value)

    def materialize_connection_token_create_request(
        self,
        value: object,
    ) -> dict[str, object]:
        return connections_support.materialize_connection_token_create_request(self, value)

    def materialize_connection_socket_create_request(
        self,
        value: object,
    ) -> dict[str, object]:
        return connections_support.materialize_connection_socket_create_request(self, value)

    def materialize_data_list_request(self, value: object) -> dict[str, object]:
        return data_support.materialize_data_list_request(self, value)

    def materialize_data_read_request(self, value: object) -> dict[str, object]:
        return data_support.materialize_data_read_request(self, value)

    def materialize_data_write_request(self, value: object) -> dict[str, object]:
        return data_support.materialize_data_write_request(self, value)

    def materialize_data_delete_request(self, value: object) -> dict[str, object]:
        return data_support.materialize_data_delete_request(self, value)

    def materialize_data_keys(self, value: object) -> list[str]:
        return data_support.materialize_data_keys(self, value)

    def materialize_data_value(self, value: object) -> object:
        return data_support.materialize_data_value(self, value)

    def materialize_data_deleted(self, value: object) -> str:
        return data_support.materialize_data_deleted(self, value)

    def materialize_context_create_request(self, value: object) -> dict[str, object]:
        return store_support.materialize_context_create_request(self, value)

    def materialize_instance_create_request(self, value: object) -> dict[str, object]:
        return store_support.materialize_instance_create_request(self, value)

    def materialize_context_delete_request(self, value: object) -> dict[str, object]:
        return store_support.materialize_context_delete_request(self, value)

    def materialize_instance_delete_request(self, value: object) -> dict[str, object]:
        return store_support.materialize_instance_delete_request(self, value)

    def discover_contexts(self, value: object) -> list[dict[str, object]]:
        return store_support.discover_contexts(self, value)

    def discover_instances(self, value: object) -> list[dict[str, object]]:
        return store_support.discover_instances(self, value)

    def discover_data(self, value: object) -> list[dict[str, object]]:
        return data_support.discover_data(self, value)

    def discover_connections(self, value: object) -> list[dict[str, object]]:
        return connections_support.discover_connections(self, value)

    def materialize_status(self, value: object) -> dict[str, object]:
        return daemon_support.materialize_status(self, value)

    def _store_offers(self, target: Mapping[str, object]) -> list[dict[str, object]]:
        return store_support._store_offers(self, target)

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
        return store_support._materialize_create_request(self, value)

    def _materialize_connection_create_request(
        self,
        value: object,
        principal_type: str,
    ) -> dict[str, object]:
        return connections_support._materialize_connection_create_request(self, value, principal_type)

    def _materialize_delete_request(self, value: object) -> dict[str, object]:
        return store_support._materialize_delete_request(self, value)

    def _materialize_data_request(
        self,
        value: object,
        operation: str,
    ) -> dict[str, object]:
        return data_support._materialize_data_request(self, value, operation)

    def _data_effect(
        self,
        operation: str,
        request: Mapping[str, object],
    ) -> object:
        return data_support._data_effect(self, operation, request)

    @staticmethod
    def _data_access(request: Mapping[str, object]) -> dict[str, object]:
        return data_support._data_access(request)

    @staticmethod
    def _data_instance_id(request: Mapping[str, object]) -> str:
        return data_support._data_instance_id(request)

    def _target_config(self, value: Mapping[str, object]) -> dict[str, object]:
        return daemon_support._target_config(self, value)

    def _request(self, value: object) -> dict[str, object]:
        return daemon_support._request(self, value)

    def _configure(self, request: Mapping[str, object]) -> None:
        return daemon_support._configure(self, request)

    def _contexts(self, target: Mapping[str, object]) -> list[dict[str, object]]:
        return store_support._contexts(self, target)

    def _instances(self, connection: Mapping[str, object]) -> list[dict[str, object]]:
        return store_support._instances(self, connection)

    def _principal(self, connection: Mapping[str, object]) -> dict[str, object]:
        return data_support._principal(self, connection)

    def _data_instance_ids(
        self,
        connection: Mapping[str, object],
        principal: Mapping[str, object],
    ) -> list[str]:
        return data_support._data_instance_ids(self, connection, principal)

    @staticmethod
    def _data_capabilities(
        principal: Mapping[str, object],
        resource: str,
    ) -> frozenset[str]:
        return data_support._data_capabilities(principal, resource)

    @staticmethod
    def _connection_resource(connection: Mapping[str, object]) -> str:
        return connections_support._connection_resource(connection)

    @staticmethod
    def _principal_matches_resource(value: object, resource: str) -> bool:
        return connections_support._principal_matches_resource(value, resource)

    def _materialize_socket_inventory(
        self,
        parent: Mapping[str, object],
        value: object,
    ) -> dict[str, object]:
        return connections_support._materialize_socket_inventory(self, parent, value)

    def _connection_create_capabilities(
        self,
        request: Mapping[str, object],
    ) -> tuple[str, dict[str, list[str]]]:
        return connections_support._connection_create_capabilities(self, request)

    @staticmethod
    def _validate_created_principal(
        record: Mapping[str, object],
        request: Mapping[str, object],
        resource: str,
    ) -> None:
        return connections_support._validate_created_principal(record, request, resource)

    @staticmethod
    def _validate_principal_record(
        record: Mapping[str, object],
        principal_type: str,
    ) -> None:
        return connections_support._validate_principal_record(record, principal_type)

    def _project_control_context(
        self,
        target: Mapping[str, object],
        metadata: Mapping[str, object],
    ) -> dict[str, object]:
        return store_support._project_control_context(self, target, metadata)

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
        return store_support._store_effect(self, field, request)

    def _connection_effect(
        self,
        field: str,
        request: Mapping[str, object],
    ) -> dict[str, object]:
        return connections_support._connection_effect(self, field, request)

    @staticmethod
    def _running(request: Mapping[str, object]) -> bool:
        return daemon_support._running(request)
