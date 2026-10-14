from __future__ import annotations

import hashlib
import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from dix.core import CompositionComponent, ModuleComponent, create_core_component_registry
from dix.core.composition import CompositionInstanceSpec
from dix.modules import first_party_module_path


def _graph(tmp_path: Path):
    registry = create_core_component_registry()
    modules = registry.require("module", ModuleComponent)
    compositions = registry.require("composition", CompositionComponent)
    for module_id in ("dix/state", "dix/cli", "dix/norn", "dix/roba"):
        modules.load_module(first_party_module_path(module_id), module_id=module_id)
    instance = compositions.create_instance(
        CompositionInstanceSpec("roba_loom", "dix/roba/loom", {}, tmp_path),
        owner_scope_id="test",
    )
    return modules, compositions, instance


def _config(tmp_path: Path, daemon_id: str = "connection-proof") -> dict[str, object]:
    return {
        "daemon_id": daemon_id,
        "runtime_root": str(tmp_path / "runtime"),
        "logs_root": str(tmp_path / "logs"),
        "timeout": 5.0,
    }


def _capability(tmp_path: Path) -> dict[str, object]:
    return {
        **_config(tmp_path),
        "pid": 4242,
        "daemon_socket": str(tmp_path / "daemon.sock"),
        "control_socket": str(tmp_path / "control.sock"),
        "control_token": "in-memory-proof-token",
    }


def _control_context(tmp_path: Path) -> dict[str, object]:
    return {
        **_capability(tmp_path),
        "context_id": "alpha",
        "context_name": "Alpha",
        "context_locator": f"unix:{tmp_path / 'contexts' / 'alpha.sock'}",
        "context_created_at": "2026-09-28T00:00:00Z",
        "context_updated_at": "2026-09-28T00:00:01Z",
    }


def _direct_context(tmp_path: Path) -> dict[str, object]:
    return {
        "context_id": "alpha",
        "context_locator": f"unix:{tmp_path / 'contexts' / 'alpha.sock'}",
        "token": "context-owner-token",
        "timeout": 5.0,
    }


def _instance_connection(tmp_path: Path) -> dict[str, object]:
    return {**_direct_context(tmp_path), "instance_id": "work"}


def _socket_context(tmp_path: Path) -> dict[str, object]:
    return {
        "context_id": "alpha",
        "context_locator": f"unix:{tmp_path / 'sockets' / 'reader.sock'}",
        "timeout": 5.0,
    }


def _socket_instance(tmp_path: Path) -> dict[str, object]:
    return {**_socket_context(tmp_path), "instance_id": "work"}


def _assert_reference(reference: dict[str, object], object_id: str) -> None:
    assert tuple(reference) == ("object_id", "description", "value")
    assert reference["object_id"] == object_id
    assert isinstance(reference["description"], str) and reference["description"]


def _select(references: list[dict[str, object]], object_id: str) -> dict[str, object]:
    matches = [item for item in references if item.get("object_id") == object_id]
    assert len(matches) == 1
    return matches[0]


def _environment(config: dict[str, object]) -> dict[str, str]:
    return {
        **{key: value for key, value in os.environ.items() if not key.startswith("ROBA_")},
        "ROBA_RUNTIME_ROOT": str(config["runtime_root"]),
        "ROBA_LOGS_ROOT": str(config["logs_root"]),
    }


def _cleanup(config: dict[str, object]) -> None:
    from roba import resolve_daemon_locator, stop_daemon

    environment = _environment(config)
    daemon_id = str(config["daemon_id"])
    endpoint = resolve_daemon_locator(f"id:{daemon_id}", env=environment).socket
    if endpoint.is_socket():
        stop_daemon(
            daemon=f"id:{daemon_id}",
            timeout=float(config["timeout"]),
            env=environment,
        )
    shutil.rmtree(Path(str(config["runtime_root"])), ignore_errors=True)
    shutil.rmtree(Path(str(config["logs_root"])), ignore_errors=True)


def _to_daemon_connect(execute, connection: dict[str, object]) -> dict[str, object]:
    daemon = _select(execute(connection, "connection"), "daemon")
    return _select(execute(daemon["value"], "daemon"), "connect")


def _to_store_connect(execute, connection: dict[str, object]) -> dict[str, object]:
    store = _select(execute(connection, "connection"), "store")
    return _select(execute(store["value"], "store"), "connect")


def _to_data_connect(execute, connection: dict[str, object]) -> dict[str, object]:
    data = _select(execute(connection, "connection"), "data")
    return _select(execute(data["value"], "data"), "connect")


def _start_capability(execute, config: dict[str, object]) -> dict[str, object]:
    connection = _select(execute(config), "connection")
    connect = _to_daemon_connect(execute, connection["value"])
    start = _select(execute(connect["value"], "connect"), "start")
    value = _select(execute(start["value"], "start"), "connection")["value"]
    assert isinstance(value, dict)
    return value


def test_roba_loom_exposes_only_recursive_store_surface(tmp_path: Path) -> None:
    _modules, _compositions, instance = _graph(tmp_path)

    assert {item.id for item in instance.api.functions()} == {
        "discover_contexts",
        "discover_connections",
        "discover_data",
        "discover_instances",
        "execute",
        "handle_daemon",
        "handle_data",
        "handle_data_delete",
        "handle_data_list",
        "handle_data_read",
        "handle_data_write",
        "handle_context_create",
        "handle_context_delete",
        "handle_connections",
        "handle_create_socket",
        "handle_create_token",
        "handle_instance_create",
        "handle_instance_delete",
        "handle_start",
        "handle_status",
        "handle_stop",
        "handle_store",
        "materialize_connection",
        "materialize_connection_socket",
        "materialize_connection_socket_create_request",
        "materialize_connection_token",
        "materialize_connection_token_create_request",
        "materialize_connections_target",
        "materialize_context_create_request",
        "materialize_context_delete_request",
        "materialize_daemon_target",
        "materialize_data_delete_request",
        "materialize_data_list_request",
        "materialize_data_read_request",
        "materialize_data_target",
        "materialize_data_write_request",
        "materialize_instance_create_request",
        "materialize_instance_delete_request",
        "materialize_store_target",
    }


def test_basic_connection_preserves_daemon_path_without_store(tmp_path: Path) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    config = _config(tmp_path)

    entry = execute(config)
    assert len(entry) == 1
    _assert_reference(entry[0], "connection")
    assert entry[0]["value"] == config
    targets = execute(config, "connection")
    assert [item["object_id"] for item in targets] == ["daemon"]
    assert targets[0]["value"] == {**config, "target": "daemon"}
    connect = execute(targets[0]["value"], "daemon")
    assert len(connect) == 1
    _assert_reference(connect[0], "connect")
    assert connect[0]["value"] == {**config, "target": "daemon"}
    assert not Path(str(config["runtime_root"])).exists()


@pytest.mark.parametrize(
    ("connection", "expected_targets"),
    [
        (_config, ["daemon"]),
        (_capability, ["daemon", "store", "data"]),
        (_control_context, ["store", "data"]),
        (_direct_context, ["store", "data", "connections"]),
        (_instance_connection, ["store", "data", "connections"]),
        (_socket_context, ["store", "data"]),
        (_socket_instance, ["store", "data"]),
    ],
)
def test_root_accepts_each_canonical_connection_variant(
    tmp_path: Path,
    connection,
    expected_targets: list[str],
) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    value = connection(tmp_path)

    entry = execute(value)

    assert len(entry) == 1
    _assert_reference(entry[0], "connection")
    assert entry[0]["value"] == value
    assert [
        item["object_id"] for item in execute(entry[0]["value"], "connection")
    ] == expected_targets


def test_capability_offers_daemon_store_and_data_without_reduction(tmp_path: Path) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    capability = _capability(tmp_path)

    targets = execute(capability, "connection")
    assert [item["object_id"] for item in targets] == ["daemon", "store", "data"]
    assert targets[0]["value"] == {**capability, "target": "daemon"}
    assert targets[1]["value"] == {**capability, "target": "store"}
    assert targets[2]["value"] == {**capability, "target": "data"}
    for selected in targets:
        connected = execute(selected["value"], selected["object_id"])
        assert len(connected) == 1
        _assert_reference(connected[0], "connect")
        assert connected[0]["value"] == selected["value"]
    assert not Path(str(capability["runtime_root"])).exists()


@pytest.mark.parametrize("connection", [_socket_context, _socket_instance])
def test_tokenless_socket_connections_offer_store_and_data_only(
    tmp_path: Path, connection
) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    value = connection(tmp_path)

    assert instance.api.require("materialize_connection")(value) == value
    targets = execute(value, "connection")
    assert [item["object_id"] for item in targets] == ["store", "data"]
    assert all("token" not in item["value"] for item in targets)


@pytest.mark.parametrize(
    "change",
    [
        lambda value: {**value, "token": None},
        lambda value: {**value, "token": ""},
        lambda value: {**value, "extra": True},
        lambda value: {key: item for key, item in value.items() if key != "timeout"},
    ],
)
def test_tokenless_socket_connections_reject_mixed_or_non_exact_values(
    tmp_path: Path, change
) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    value = change(_socket_context(tmp_path))

    with pytest.raises(ValueError):
        instance.api.require("execute")(value, "connection")


@pytest.mark.parametrize(
    ("connection", "materializer"),
    [
        (_control_context, "materialize_context_delete_request"),
        (_instance_connection, "materialize_instance_delete_request"),
    ],
)
def test_selected_store_connection_offers_only_delete(
    tmp_path: Path, connection, materializer: str
) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    value = connection(tmp_path)

    targets = execute(value, "connection")
    expected = ["store", "data"]
    if materializer == "materialize_instance_delete_request":
        expected.append("connections")
    assert [item["object_id"] for item in targets] == expected
    connect = _select(execute(targets[0]["value"], "store"), "connect")
    offers = execute(connect["value"], "connect")
    assert [item["object_id"] for item in offers] == ["delete"]
    assert offers[0]["value"] == value
    assert instance.api.require(materializer)(offers[0]["value"]) == value


def test_basic_connection_cannot_force_store_target(tmp_path: Path) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    config = _config(tmp_path)

    with pytest.raises(ValueError, match="Store target requires"):
        execute({**config, "target": "store"}, "store")
    with pytest.raises(ValueError, match="Store target requires"):
        execute({**config, "target": "store"}, "connect")
    with pytest.raises(ValueError, match="Data target requires"):
        execute({**config, "target": "data"}, "data")
    with pytest.raises(ValueError, match="Data target requires"):
        execute({**config, "target": "data"}, "connect")


@pytest.mark.parametrize(
    "change",
    [
        lambda value: {key: item for key, item in value.items() if key != "control_token"},
        lambda value: {**value, "control_token": ""},
        lambda value: {**value, "control_socket": "relative.sock"},
        lambda value: {**value, "target": "daemon"},
        lambda value: {**value, "extra": True},
    ],
)
def test_store_target_rejects_non_exact_values_before_effect(
    tmp_path: Path, change
) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    target = {**_capability(tmp_path), "target": "store"}
    with pytest.raises(ValueError):
        instance.api.require("execute")(change(target), "store")


@pytest.mark.parametrize(
    "value",
    [
        {"daemon_id": "only-one-field"},
        {"daemon_id": "x", "runtime_root": "r", "logs_root": "l", "timeout": 5.0,
         "control_token": "partial"},
        {"daemon_id": "x", "runtime_root": "r", "logs_root": "l", "timeout": 5.0,
         "pid": True, "daemon_socket": "d", "control_socket": "c", "control_token": "t"},
        {"context_id": "alpha", "context_locator": "id:alpha", "token": "x",
         "timeout": 5.0},
        {"context_id": "alpha", "context_locator": "unix:/tmp/a.sock", "token": "x",
         "timeout": 5.0, "instance_id": ""},
    ],
)
def test_connection_rejects_non_exact_or_invalid_variant(
    tmp_path: Path, value: dict[str, object]
) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")

    for object_id in (None, "connection"):
        with pytest.raises(ValueError):
            execute(value, object_id)


def test_context_discovery_projects_sorted_connections_and_create(tmp_path: Path) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    target = {**_capability(tmp_path), "target": "store"}
    instance.runtime._contexts = lambda _target: [
        {"id": "zeta", "name": "Zeta", "socket": str(tmp_path / "zeta.sock"),
         "created_at": "2026-09-28T00:00:02Z", "updated_at": "2026-09-28T00:00:03Z",
         "future": "must-not-leak"},
        {"id": "alpha", "name": "Alpha", "socket": str(tmp_path / "alpha.sock"),
         "created_at": "2026-09-28T00:00:00Z", "updated_at": "2026-09-28T00:00:01Z"},
    ]

    references = instance.api.require("discover_contexts")(target)
    assert [item["object_id"] for item in references] == [
        "connection", "connection", "create"
    ]
    assert [item["value"]["context_id"] for item in references] == ["alpha", "zeta", ""]
    expected = set(_capability(tmp_path)) | {
        "context_id", "context_name", "context_locator",
        "context_created_at", "context_updated_at",
    }
    for reference in references[:2]:
        _assert_reference(reference, "connection")
        assert set(reference["value"]) == expected
        assert "future" not in reference["value"]
    assert references[2]["value"] == {
        **_capability(tmp_path), "context_id": "", "name": ""
    }


def test_instance_discovery_projects_sorted_connections_and_create(tmp_path: Path) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    parent = _direct_context(tmp_path)
    instance.runtime._instances = lambda _connection: [
        {"id": "zeta", "state": {"hidden": True}},
        {"id": "alpha", "future": "must-not-leak"},
    ]

    references = instance.api.require("discover_instances")({**parent, "target": "store"})
    assert [item["object_id"] for item in references] == [
        "connection", "connection", "create"
    ]
    assert [item["value"]["instance_id"] for item in references] == ["alpha", "zeta", ""]
    for reference in references[:2]:
        assert set(reference["value"]) == set(parent) | {"instance_id"}
    assert references[2]["value"] == {
        **parent, "instance_id": "", "name": "", "state": {}
    }


@pytest.mark.parametrize("missing", ["id", "name", "socket", "created_at", "updated_at"])
def test_context_discovery_rejects_incomplete_metadata(tmp_path: Path, missing: str) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    metadata = {"id": "alpha", "name": "Alpha", "socket": str(tmp_path / "alpha.sock"),
                "created_at": "2026-09-28T00:00:00Z",
                "updated_at": "2026-09-28T00:00:01Z"}
    del metadata[missing]
    instance.runtime._contexts = lambda _target: [metadata]
    with pytest.raises(ValueError, match=missing):
        instance.api.require("discover_contexts")({**_capability(tmp_path), "target": "store"})


def test_real_daemon_lifecycle_remains_canonical(tmp_path: Path) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    config = _config(tmp_path, "life")
    try:
        connect = _to_daemon_connect(execute, _select(execute(config), "connection")["value"])
        assert [item["object_id"] for item in execute(connect["value"], "connect")] == ["start"]
        capability = _start_capability(execute, config)
        assert set(capability) == set(config) | {
            "pid", "daemon_socket", "control_socket", "control_token"
        }
        running = execute(_to_daemon_connect(execute, capability)["value"], "connect")
        assert [item["object_id"] for item in running] == ["status", "stop"]
        status = execute(_select(running, "status")["value"], "status")
        assert _select(status, "daemon_status")["value"]["daemon_id"] == "life"
        stopped = execute(_select(running, "stop")["value"], "stop")
        assert _select(stopped, "connection")["value"] == config
    finally:
        _cleanup(config)


def test_real_store_discovery_traverses_contexts_and_instances(tmp_path: Path) -> None:
    from roba import RobaClient, create_context

    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    with TemporaryDirectory(prefix="dix-store-") as raw:
        config = _config(Path(raw), "stores")
        try:
            capability = _start_capability(execute, config)
            control_connect = _to_store_connect(execute, capability)
            assert [item["object_id"] for item in execute(control_connect["value"], "connect")] == [
                "create"
            ]
            environment = _environment(config)
            create_context(context_id="zeta", name="Zeta",
                           control=f"unix:{capability['control_socket']}",
                           control_token=str(capability["control_token"]), env=environment)
            alpha = create_context(context_id="alpha", name="Alpha",
                                   control=f"unix:{capability['control_socket']}",
                                   control_token=str(capability["control_token"]), env=environment)
            contexts = execute(control_connect["value"], "connect")
            assert [item["object_id"] for item in contexts] == [
                "connection", "connection", "create"
            ]
            assert [item["value"]["context_id"] for item in contexts] == ["alpha", "zeta", ""]
            for reference in contexts[:2]:
                assert [item["object_id"] for item in execute(
                    _to_store_connect(execute, reference["value"])["value"], "connect"
                )] == ["delete"]

            direct = {"context_id": "alpha", "context_locator": str(alpha.direct_locator),
                      "token": alpha.owner_token, "timeout": 5.0}
            client = RobaClient(env={}, timeout=5.0).context(
                locator=str(alpha.direct_locator), token=alpha.owner_token
            )
            client.instance_create(instance_id="zeta", state={"hidden": True})
            client.instance_create(instance_id="alpha")
            instances = execute(_to_store_connect(execute, direct)["value"], "connect")
            assert [item["object_id"] for item in instances] == [
                "connection", "connection", "create"
            ]
            assert [item["value"]["instance_id"] for item in instances] == ["alpha", "zeta", ""]
            assert [item["object_id"] for item in execute(
                _to_store_connect(execute, instances[0]["value"])["value"], "connect"
            )] == ["delete"]
        finally:
            _cleanup(config)


def test_real_data_navigation_reuses_connections_and_principal_capabilities(
    tmp_path: Path,
) -> None:
    from roba import RobaClient, create_context

    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    with TemporaryDirectory(prefix="dix-data-nav-") as raw:
        config = _config(Path(raw), "data-nav")
        try:
            capability = _start_capability(execute, config)
            environment = _environment(config)
            zeta = create_context(
                context_id="zeta",
                control=f"unix:{capability['control_socket']}",
                control_token=str(capability["control_token"]),
                env=environment,
            )
            alpha = create_context(
                context_id="alpha",
                control=f"unix:{capability['control_socket']}",
                control_token=str(capability["control_token"]),
                env=environment,
            )
            assert zeta.context_id == "zeta"

            store_contexts = execute(
                _to_store_connect(execute, capability)["value"], "connect"
            )
            data_contexts = execute(
                _to_data_connect(execute, capability)["value"], "connect"
            )
            assert [item["object_id"] for item in data_contexts] == [
                "connection",
                "connection",
            ]
            assert [item["value"] for item in data_contexts] == [
                item["value"] for item in store_contexts[:2]
            ]

            direct = {
                "context_id": "alpha",
                "context_locator": str(alpha.direct_locator),
                "token": alpha.owner_token,
                "timeout": 5.0,
            }
            owner = RobaClient(env={}, timeout=5.0).context(
                locator=str(alpha.direct_locator), token=alpha.owner_token
            )
            owner.instance_create(instance_id="zeta", state={"z": 1})
            owner.instance_create(instance_id="alpha", state={"a": 1})
            owner.instance_create(instance_id="grant-only")

            owner_offers = execute(
                _to_data_connect(execute, direct)["value"], "connect"
            )
            assert [item["object_id"] for item in owner_offers] == [
                "connection",
                "connection",
                "connection",
                "list",
                "read",
                "write",
                "delete",
            ]
            owner_children = owner_offers[:3]
            assert [item["value"]["instance_id"] for item in owner_children] == [
                "alpha",
                "grant-only",
                "zeta",
            ]
            store_instances = execute(
                _to_store_connect(execute, direct)["value"], "connect"
            )
            assert [item["value"] for item in owner_children] == [
                item["value"] for item in store_instances[:3]
            ]

            reader = owner.token_create(
                token_id="reader", read=["instance:zeta"]
            )
            writer = owner.token_create(
                token_id="writer", write=["instance:alpha"]
            )
            grant_only = owner.token_create(
                token_id="grant-only-token", grant=["instance:grant-only"]
            )
            mixed = owner.token_create(
                token_id="mixed",
                read=["context", "instance:zeta"],
                grant=["instance:grant-only"],
            )

            def restricted(secret: object) -> dict[str, object]:
                return {**direct, "token": str(secret)}

            reader_offers = execute(
                _to_data_connect(execute, restricted(reader["token"]))["value"],
                "connect",
            )
            assert [item["object_id"] for item in reader_offers] == ["connection"]
            reader_instance = reader_offers[0]["value"]
            assert reader_instance == {
                **restricted(reader["token"]),
                "instance_id": "zeta",
            }
            assert [item["object_id"] for item in execute(
                _to_data_connect(execute, reader_instance)["value"], "connect"
            )] == ["list", "read"]

            writer_offers = execute(
                _to_data_connect(execute, restricted(writer["token"]))["value"],
                "connect",
            )
            assert [item["value"]["instance_id"] for item in writer_offers] == [
                "alpha"
            ]
            assert [item["object_id"] for item in execute(
                _to_data_connect(execute, writer_offers[0]["value"])["value"],
                "connect",
            )] == ["write", "delete"]

            assert execute(
                _to_data_connect(execute, restricted(grant_only["token"]))["value"],
                "connect",
            ) == []
            mixed_offers = execute(
                _to_data_connect(execute, restricted(mixed["token"]))["value"],
                "connect",
            )
            assert [item["object_id"] for item in mixed_offers] == [
                "connection",
                "list",
                "read",
            ]
            assert mixed_offers[0]["value"]["instance_id"] == "zeta"
        finally:
            _cleanup(config)


def test_real_tokenless_socket_connections_drive_store_and_data(
    tmp_path: Path,
) -> None:
    from roba import RobaClient, TransportError, create_context

    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    with TemporaryDirectory(prefix="d56-") as raw:
        config = _config(Path(raw), "sc")
        try:
            capability = _start_capability(execute, config)
            created = create_context(
                context_id="project",
                control=f"unix:{capability['control_socket']}",
                control_token=str(capability["control_token"]),
                env=_environment(config),
            )
            owner = RobaClient(env={}, timeout=5.0).context(
                locator=str(created.direct_locator), token=created.owner_token
            )
            owner.set("seed", {"context": True})
            owner.instance_create(instance_id="work", state={"seed": "instance"})

            context_socket = owner.socket_create(
                socket_id="context-worker",
                read=["context"],
                write=["context"],
                manage=["context"],
            )
            context_connection = {
                "context_id": "project",
                "context_locator": context_socket["locator"],
                "timeout": 5.0,
            }
            assert "token" not in context_connection
            assert [item["object_id"] for item in execute(
                context_connection, "connection"
            )] == ["store", "data"]

            def data_offers(connection: dict[str, object]):
                return execute(
                    _to_data_connect(execute, connection)["value"], "connect"
                )

            def effect(
                connection: dict[str, object],
                object_id: str,
                *,
                key: str = "",
                value: object = None,
            ) -> dict[str, object]:
                request = dict(_select(data_offers(connection), object_id)["value"])
                if object_id in {"read", "write", "delete"}:
                    request["key"] = key
                if object_id == "write":
                    request["value"] = value
                return _select(execute(request, object_id), {
                    "list": "keys",
                    "read": "value",
                    "write": "value",
                    "delete": "deleted",
                }[object_id])

            context_offers = data_offers(context_connection)
            assert [item["object_id"] for item in context_offers] == [
                "list", "read", "write", "delete"
            ]
            assert effect(context_connection, "list")["value"] == ["seed"]
            assert effect(context_connection, "read", key="seed")["value"] == {
                "context": True
            }
            assert effect(
                context_connection, "write", key="socket", value=["written"]
            )["value"] == ["written"]
            assert effect(context_connection, "delete", key="socket")["value"] == "socket"

            store_offers = execute(
                _to_store_connect(execute, context_connection)["value"], "connect"
            )
            assert [item["object_id"] for item in store_offers] == ["create"]
            create_request = dict(_select(store_offers, "create")["value"])
            create_request.update(
                instance_id="socket-created", name="Socket created", state={"ok": True}
            )
            created_instance = _select(
                execute(create_request, "create"), "connection"
            )["value"]
            assert created_instance == {
                **context_connection,
                "instance_id": "socket-created",
            }
            delete_request = _select(
                execute(
                    _to_store_connect(execute, created_instance)["value"], "connect"
                ),
                "delete",
            )["value"]
            assert _select(execute(delete_request, "delete"), "connection")[
                "value"
            ] == context_connection

            instance_socket = owner.socket_create(
                socket_id="instance-worker",
                read=["instance:work"],
                write=["instance:work"],
            )
            instance_connection = {
                "context_id": "project",
                "context_locator": instance_socket["locator"],
                "timeout": 5.0,
                "instance_id": "work",
            }
            assert [item["object_id"] for item in data_offers(instance_connection)] == [
                "list", "read", "write", "delete"
            ]
            assert effect(instance_connection, "read", key="seed")["value"] == "instance"
            assert effect(
                instance_connection, "write", key="socket", value={"ok": True}
            )["value"] == {"ok": True}
            assert effect(instance_connection, "delete", key="socket")["value"] == "socket"

            with pytest.raises(TransportError, match="400"):
                RobaClient(env={}, timeout=5.0).context(
                    locator=context_socket["locator"], token=created.owner_token
                ).connect()
        finally:
            _cleanup(config)


def test_real_scoped_connection_inventory_is_ordered_public_and_native_authorized(
    tmp_path: Path,
) -> None:
    from roba import RobaClient, TransportError, create_context

    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    with TemporaryDirectory(prefix="d56-") as raw:
        config = _config(Path(raw), "ci")
        try:
            capability = _start_capability(execute, config)
            created = create_context(
                context_id="project",
                control=f"unix:{capability['control_socket']}",
                control_token=str(capability["control_token"]),
                env=_environment(config),
            )
            parent = {
                "context_id": "project",
                "context_locator": str(created.direct_locator),
                "token": created.owner_token,
                "timeout": 5.0,
            }
            owner = RobaClient(env={}, timeout=5.0).context(
                locator=str(created.direct_locator), token=created.owner_token
            )
            owner.instance_create(instance_id="work")
            owner.token_create(token_id="z-context", read=["context"])
            owner.token_create(token_id="a-context", write=["context"])
            owner.token_create(token_id="pair", read=["context"])
            owner.token_create(token_id="instance-only", read=["instance:work"])
            owner.token_create(token_id="accessless")
            pair_socket = owner.socket_create(socket_id="pair", read=["context"])
            owner.socket_create(socket_id="z-instance", read=["instance:work"])

            targets = execute(parent, "connection")
            assert [item["object_id"] for item in targets] == [
                "store", "data", "connections"
            ]
            connections = _select(targets, "connections")
            assert connections["value"] == {**parent, "target": "connections"}
            connected = _select(
                execute(connections["value"], "connections"), "connect"
            )
            inventory = execute(connected["value"], "connect")
            assert [item["object_id"] for item in inventory] == [
                "token", "token", "token", "socket", "create_token", "create_socket"
            ]
            assert [item["value"]["id"] for item in inventory[:3]] == [
                "a-context", "pair", "z-context"
            ]
            assert inventory[3]["value"]["record"]["id"] == "pair"
            assert all(
                "token" not in item["value"] and "digest" not in item["value"]
                for item in inventory[:3]
            )
            assert execute(inventory[0]["value"], "token") == []

            socket_target = inventory[3]["value"]
            assert socket_target["record"]["locator"] == pair_socket["locator"]
            assert socket_target["connection"] == {
                "context_id": "project",
                "context_locator": pair_socket["locator"],
                "timeout": 5.0,
            }
            assert created.owner_token not in repr(socket_target)
            assert _select(execute(socket_target, "socket"), "connection")[
                "value"
            ] == socket_target["connection"]
            for form in inventory[-2:]:
                assert form["value"] == {
                    **parent,
                    "connection_id": "",
                    "name": "",
                    "read": False,
                    "write": False,
                    "manage": False,
                    "grant": False,
                }

            instance_parent = {**parent, "instance_id": "work"}
            instance_target = _select(
                execute(instance_parent, "connection"), "connections"
            )
            instance_connect = _select(
                execute(instance_target["value"], "connections"), "connect"
            )
            instance_inventory = execute(instance_connect["value"], "connect")
            assert [item["object_id"] for item in instance_inventory] == [
                "token", "socket", "create_token", "create_socket"
            ]
            assert instance_inventory[0]["value"]["id"] == "instance-only"
            assert instance_inventory[1]["value"]["record"]["id"] == "z-instance"
            assert instance_inventory[1]["value"]["connection"] == {
                "context_id": "project",
                "context_locator": instance_inventory[1]["value"]["record"]["locator"],
                "timeout": 5.0,
                "instance_id": "work",
            }

            grantor = owner.token_create(token_id="grantor", grant=["context"])
            grant_parent = {**parent, "token": grantor["token"]}
            grant_target = _select(
                execute(grant_parent, "connection"), "connections"
            )
            grant_connect = _select(
                execute(grant_target["value"], "connections"), "connect"
            )
            visible = execute(grant_connect["value"], "connect")
            assert [item["value"]["id"] for item in visible if item["object_id"] == "token"] == [
                "a-context", "grantor", "pair", "z-context"
            ]
            owner.token_delete(token_id="grantor")
            with pytest.raises(TransportError, match="401"):
                execute(grant_connect["value"], "connect")
        finally:
            _cleanup(config)


def test_connection_inventory_delegates_once_per_native_namespace(
    tmp_path: Path,
) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    calls: list[tuple[str, str, dict[str, object]]] = []
    timestamp = "2026-10-08T00:00:00Z"

    class InventoryApi:
        def __init__(self, principal_type: str) -> None:
            self.principal_type = principal_type

        def require(self, function_id: str):
            assert function_id == "list"

            def invoke(**kwargs):
                calls.append((self.principal_type, function_id, kwargs))
                record: dict[str, object] = {
                    "type": self.principal_type,
                    "id": self.principal_type,
                    "name": self.principal_type,
                    "owner": False,
                    "access": {"context": ["read"]},
                    "created_at": timestamp,
                    "updated_at": timestamp,
                }
                if self.principal_type == "socket":
                    record.update(
                        socket="/tmp/dix-inventory.sock",
                        locator="unix:/tmp/dix-inventory.sock",
                    )
                return [record]

            return invoke

    instance.runtime.roba_token = InventoryApi("token")
    instance.runtime.roba_socket = InventoryApi("socket")
    parent = _direct_context(tmp_path)
    target = _select(execute(parent, "connection"), "connections")
    connect = _select(execute(target["value"], "connections"), "connect")
    inventory = execute(connect["value"], "connect")

    assert [item["object_id"] for item in inventory] == [
        "token", "socket", "create_token", "create_socket"
    ]
    assert [item[:2] for item in calls] == [("token", "list"), ("socket", "list")]
    assert all(
        call[2] == {
            "context_access": {
                "context_locator": parent["context_locator"],
                "token": parent["token"],
            },
            "timeout": 5.0,
        }
        for call in calls
    )


def test_real_scoped_connection_creation_returns_immediately_usable_connections(
    tmp_path: Path,
) -> None:
    from roba import ResourceNotFound, RobaClient, TransportError, create_context

    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    with TemporaryDirectory(prefix="d56-") as raw:
        config = _config(Path(raw), "cc")
        try:
            capability = _start_capability(execute, config)
            created = create_context(
                context_id="project",
                control=f"unix:{capability['control_socket']}",
                control_token=str(capability["control_token"]),
                env=_environment(config),
            )
            parent = {
                "context_id": "project",
                "context_locator": str(created.direct_locator),
                "token": created.owner_token,
                "timeout": 5.0,
            }
            owner = RobaClient(env={}, timeout=5.0).context(
                locator=str(created.direct_locator), token=created.owner_token
            )
            owner.instance_create(instance_id="work", state={"seed": "value"})

            def inventory(connection: dict[str, object]):
                target = _select(execute(connection, "connection"), "connections")
                connect = _select(
                    execute(target["value"], "connections"), "connect"
                )
                return execute(connect["value"], "connect")

            def create_connection(
                connection: dict[str, object],
                object_id: str,
                connection_id: str,
                **capabilities: bool,
            ) -> dict[str, object]:
                request = dict(_select(inventory(connection), object_id)["value"])
                request.update(
                    connection_id=connection_id,
                    name=connection_id.replace("-", " ").title(),
                    **capabilities,
                )
                return _select(execute(request, object_id), "connection")["value"]

            context_token = create_connection(
                parent,
                "create_token",
                "context-token",
                read=True,
                write=True,
            )
            assert set(context_token) == {
                "context_id", "context_locator", "token", "timeout"
            }
            assert context_token["context_locator"] == parent["context_locator"]
            token_client = owner.with_token(str(context_token["token"]))
            token_client.set("token", "usable")
            assert token_client.get("token") == "usable"
            assert owner.token_info(token_id="context-token")["access"] == {
                "context": ["read", "write"]
            }

            context_socket = create_connection(
                parent,
                "create_socket",
                "context-socket",
                read=True,
                write=True,
                manage=True,
            )
            assert set(context_socket) == {
                "context_id", "context_locator", "timeout"
            }
            assert owner.socket_info(socket_id="context-socket")["access"] == {
                "context": ["manage", "read", "write"]
            }
            socket_client = RobaClient(env={}, timeout=5.0).context(
                locator=str(context_socket["context_locator"]), token=None
            )
            socket_client.set("socket", {"usable": True})
            assert socket_client.get("socket") == {"usable": True}

            instance_parent = {**parent, "instance_id": "work"}
            instance_token = create_connection(
                instance_parent,
                "create_token",
                "instance-token",
                read=True,
                write=True,
            )
            assert instance_token == {
                **instance_parent,
                "token": instance_token["token"],
            }
            token_instance = owner.with_token(
                str(instance_token["token"])
            ).with_scope("id:work")
            assert token_instance.get("seed") == "value"
            token_instance.set("token", 1)

            instance_socket = create_connection(
                instance_parent,
                "create_socket",
                "instance-socket",
                read=True,
                write=True,
            )
            assert set(instance_socket) == {
                "context_id", "context_locator", "timeout", "instance_id"
            }
            socket_instance = RobaClient(env={}, timeout=5.0).context(
                locator=str(instance_socket["context_locator"]), token=None,
                scope="id:work",
            )
            assert socket_instance.get("seed") == "value"
            socket_instance.set("socket", 2)

            current = inventory(parent)
            existing_token = next(
                item for item in current
                if item["object_id"] == "token"
                and item["value"]["id"] == "context-token"
            )
            assert "token" not in existing_token["value"]
            existing_socket = next(
                item for item in current
                if item["object_id"] == "socket"
                and item["value"]["record"]["id"] == "context-socket"
            )
            assert existing_socket["value"]["connection"] == context_socket

            blank = dict(_select(current, "create_token")["value"])
            blank.update(connection_id="not-created", name="Not created")
            before = owner.tokens()
            with pytest.raises(ValueError, match="at least one capability"):
                execute(blank, "create_token")
            assert owner.tokens() == before
            with pytest.raises(ValueError):
                execute({**blank, "resource": "instance:work"}, "create_token")
            with pytest.raises(ValueError):
                execute({**blank, "read": 1}, "create_token")

            collision = {
                **blank,
                "connection_id": "context-token",
                "read": True,
            }
            with pytest.raises(TransportError, match="409"):
                execute(collision, "create_token")

            reader = owner.token_create(token_id="reader", read=["context"])
            reader_parent = {**parent, "token": reader["token"]}
            denied = dict(_select(inventory(reader_parent), "create_token")["value"])
            denied.update(connection_id="denied", read=True)
            with pytest.raises(TransportError, match="403"):
                execute(denied, "create_token")

            grantor = owner.token_create(token_id="stale", grant=["context"])
            stale_parent = {**parent, "token": grantor["token"]}
            stale = dict(_select(inventory(stale_parent), "create_socket")["value"])
            stale.update(connection_id="stale-socket", read=True)
            owner.token_delete(token_id="stale")
            with pytest.raises(TransportError, match="401"):
                execute(stale, "create_socket")

            missing_parent = {**parent, "instance_id": "missing"}
            missing = dict(_select(inventory(missing_parent), "create_token")["value"])
            missing.update(connection_id="missing", read=True)
            with pytest.raises((ResourceNotFound, TransportError)):
                execute(missing, "create_token")
        finally:
            _cleanup(config)


@pytest.mark.parametrize("principal_type", ["token", "socket"])
def test_connection_creation_delegates_exactly_once_to_selected_workhorse(
    tmp_path: Path,
    principal_type: str,
) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    calls: list[tuple[str, dict[str, object]]] = []
    timestamp = "2026-10-08T00:00:00Z"

    class CreateApi:
        def require(self, function_id: str):
            assert function_id == "create"

            def invoke(**kwargs):
                calls.append((function_id, kwargs))
                record: dict[str, object] = {
                    "type": principal_type,
                    "id": kwargs[f"{principal_type}_id"],
                    "name": kwargs["name"],
                    "owner": False,
                    "access": {"context": ["grant", "read"]},
                    "created_at": timestamp,
                    "updated_at": timestamp,
                }
                if principal_type == "token":
                    record["token"] = "one-time-secret"
                else:
                    record.update(
                        socket="/tmp/dix-created.sock",
                        locator="unix:/tmp/dix-created.sock",
                    )
                return record

            return invoke

    if principal_type == "token":
        instance.runtime.roba_token = CreateApi()
    else:
        instance.runtime.roba_socket = CreateApi()
    parent = _direct_context(tmp_path)
    request = {
        **parent,
        "connection_id": "created",
        "name": "Created",
        "read": True,
        "write": False,
        "manage": False,
        "grant": True,
    }
    result = instance.api.require("execute")(request, f"create_{principal_type}")

    assert len(calls) == 1
    assert calls[0] == (
        "create",
        {
            "context_access": {
                "context_locator": parent["context_locator"],
                "token": parent["token"],
            },
            f"{principal_type}_id": "created",
            "name": "Created",
            "timeout": 5.0,
            "read": ["context"],
            "write": [],
            "manage": [],
            "grant": ["context"],
        },
    )
    created = _select(result, "connection")["value"]
    if principal_type == "token":
        assert created == {**parent, "token": "one-time-secret"}
    else:
        assert created == {
            "context_id": parent["context_id"],
            "context_locator": "unix:/tmp/dix-created.sock",
            "timeout": parent["timeout"],
        }


def test_real_terminal_data_operations_preserve_rights_values_and_topology(
    tmp_path: Path,
) -> None:
    from roba import RobaClient, StateKeyNotFound, TransportError, create_context

    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    with TemporaryDirectory(prefix="dix-data-effects-") as raw:
        config = _config(Path(raw), "data-effects")
        try:
            capability = _start_capability(execute, config)
            created = create_context(
                context_id="project",
                control=f"unix:{capability['control_socket']}",
                control_token=str(capability["control_token"]),
                env=_environment(config),
            )
            direct = {
                "context_id": "project",
                "context_locator": str(created.direct_locator),
                "token": created.owner_token,
                "timeout": 5.0,
            }
            owner = RobaClient(env={}, timeout=5.0).context(
                locator=str(created.direct_locator), token=created.owner_token
            )
            owner.set("z-key", "z-value")
            owner.set("a-key", {"nested": [1, {"ok": True}]})
            owner.instance_create(
                instance_id="work",
                state={"nested": {"items": [1, 2]}, "plain": 7},
            )

            def offers(connection: dict[str, object]) -> list[dict[str, object]]:
                connect = _to_data_connect(execute, connection)
                return execute(connect["value"], "connect")

            def effect(
                connection: dict[str, object],
                object_id: str,
                *,
                key: str = "",
                value: object = None,
            ) -> dict[str, object]:
                selected = _select(offers(connection), object_id)
                request = dict(selected["value"])
                if object_id in {"read", "write", "delete"}:
                    request["key"] = key
                if object_id == "write":
                    request["value"] = value
                result = execute(request, object_id)
                assert len(result) == 1
                return result[0]

            listed = effect(direct, "list")
            _assert_reference(listed, "keys")
            assert listed["value"] == ["a-key", "z-key"]
            assert "z-value" not in repr(listed)
            read_nested = effect(direct, "read", key="a-key")
            _assert_reference(read_nested, "value")
            assert read_nested["value"] == {"nested": [1, {"ok": True}]}
            written = effect(
                direct,
                "write",
                key="written",
                value={"deep": [False, None, {"number": 3}]},
            )
            _assert_reference(written, "value")
            assert written["value"] == {"deep": [False, None, {"number": 3}]}
            assert set(written) == {"object_id", "description", "value"}
            deleted = effect(direct, "delete", key="written")
            _assert_reference(deleted, "deleted")
            assert deleted["value"] == "written"

            principals = {
                "context-ro": owner.token_create(
                    token_id="context-ro", read=["context"]
                ),
                "context-wo": owner.token_create(
                    token_id="context-wo", write=["context"]
                ),
                "instance-ro": owner.token_create(
                    token_id="instance-ro", read=["instance:work"]
                ),
                "instance-wo": owner.token_create(
                    token_id="instance-wo", write=["instance:work"]
                ),
                "instance-rw": owner.token_create(
                    token_id="instance-rw",
                    read=["instance:work"],
                    write=["instance:work"],
                ),
            }

            def token_connection(name: str, *, instance_id: str = ""):
                result = {**direct, "token": str(principals[name]["token"])}
                if instance_id:
                    result["instance_id"] = instance_id
                return result

            assert [item["object_id"] for item in offers(
                token_connection("context-ro")
            )] == ["list", "read"]
            context_wo = token_connection("context-wo")
            assert [item["object_id"] for item in offers(context_wo)] == [
                "write",
                "delete",
            ]
            assert effect(
                context_wo, "write", key="wo", value={"known": "writer"}
            )["value"] == {"known": "writer"}
            with pytest.raises(TransportError, match="403"):
                owner.with_token(str(principals["context-wo"]["token"])).get("wo")
            assert effect(context_wo, "delete", key="wo")["value"] == "wo"

            instance_ro = token_connection("instance-ro", instance_id="work")
            instance_wo = token_connection("instance-wo", instance_id="work")
            instance_rw = token_connection("instance-rw", instance_id="work")
            assert [item["object_id"] for item in offers(instance_ro)] == [
                "list",
                "read",
            ]
            assert [item["object_id"] for item in offers(instance_wo)] == [
                "write",
                "delete",
            ]
            assert [item["object_id"] for item in offers(instance_rw)] == [
                "list",
                "read",
                "write",
                "delete",
            ]
            assert effect(instance_ro, "list")["value"] == ["nested", "plain"]
            assert effect(instance_ro, "read", key="nested")["value"] == {
                "items": [1, 2]
            }
            assert effect(
                instance_wo, "write", key="wo", value=["submitted"]
            )["value"] == ["submitted"]
            with pytest.raises(TransportError, match="403"):
                owner.with_token(
                    str(principals["instance-wo"]["token"])
                ).with_scope("id:work").get("wo")
            assert effect(instance_wo, "delete", key="wo")["value"] == "wo"

            stale_read = _select(offers(instance_ro), "read")
            stale_request = {**stale_read["value"], "key": "plain"}
            owner.token_access(token_id="instance-ro")
            with pytest.raises(TransportError, match="403"):
                execute(stale_request, "read")

            stale_key = _select(offers(instance_rw), "read")
            stale_key_request = {**stale_key["value"], "key": "plain"}
            owner.with_scope("id:work").delete("plain")
            with pytest.raises(StateKeyNotFound):
                execute(stale_key_request, "read")

            instance_delete_key = effect(
                instance_rw,
                "write",
                key="work",
                value="not-topology",
            )
            assert instance_delete_key["value"] == "not-topology"
            assert owner.instance_snapshot(instance_id="work")["id"] == "work"
            assert owner.connect()["context"]["id"] == "project"

            data_child = next(
                item["value"]
                for item in offers(direct)
                if item["object_id"] == "connection"
                and item["value"]["instance_id"] == "work"
            )
            store_child = next(
                item["value"]
                for item in execute(
                    _to_store_connect(execute, direct)["value"], "connect"
                )
                if item["object_id"] == "connection"
                and item["value"]["instance_id"] == "work"
            )
            assert data_child == store_child
            assert [item["object_id"] for item in execute(
                _to_store_connect(execute, data_child)["value"], "connect"
            )] == ["delete"]
        finally:
            _cleanup(config)


def test_real_store_lifecycle_returns_only_canonical_child_and_parent_connections(
    tmp_path: Path,
) -> None:
    from roba import ResourceNotFound, RobaClient, TransportError, principal_socket

    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    with TemporaryDirectory(prefix="dix-store-life-") as raw:
        config = _config(Path(raw), "store-life")
        try:
            capability = _start_capability(execute, config)
            control_connect = _to_store_connect(execute, capability)
            context_create = _select(execute(control_connect["value"], "connect"), "create")
            context_request = {
                **context_create["value"],
                "context_id": "project",
                "name": "Project",
            }
            context_result = execute(context_request, "create")
            direct = _select(context_result, "connection")["value"]
            assert set(direct) == {
                "context_id", "context_locator", "token", "timeout"
            }
            assert direct["context_id"] == "project"
            assert str(direct["context_locator"]).startswith("unix:")
            assert isinstance(direct["token"], str) and direct["token"]
            assert not principal_socket(
                "store-life", "dix.control", "project", _environment(config)
            ).exists()
            assert not (
                Path(str(config["runtime_root"]))
                / "daemons"
                / "store-life"
                / "contexts"
                / "dix.control"
            ).exists()
            with pytest.raises(TransportError, match="409"):
                execute(context_request, "create")

            owner = RobaClient(env={}, timeout=5.0).context(
                locator=str(direct["context_locator"]),
                token=str(direct["token"]),
            )
            reader = owner.token_create(token_id="reader", read=["context"])
            reader_connection = {**direct, "token": str(reader["token"])}
            denied_create = _select(
                execute(
                    _to_store_connect(execute, reader_connection)["value"],
                    "connect",
                ),
                "create",
            )
            with pytest.raises(TransportError, match="403"):
                execute(
                    {
                        **denied_create["value"],
                        "instance_id": "denied",
                        "name": "Denied",
                    },
                    "create",
                )

            context_connect = _to_store_connect(execute, direct)
            instance_create = _select(execute(context_connect["value"], "connect"), "create")
            instance_request = {
                **instance_create["value"],
                "instance_id": "work",
                "name": "Work",
                "state": {"position": 1},
            }
            instance_result = execute(instance_request, "create")
            child = _select(instance_result, "connection")["value"]
            assert child == {**direct, "instance_id": "work"}
            with pytest.raises(TransportError, match="409"):
                execute(instance_request, "create")

            stale_created = execute(
                {
                    **instance_create["value"],
                    "instance_id": "externally-deleted",
                    "name": "Externally deleted",
                },
                "create",
            )
            stale_child = _select(stale_created, "connection")["value"]
            stale_delete = _select(
                execute(
                    _to_store_connect(execute, stale_child)["value"],
                    "connect",
                ),
                "delete",
            )
            owner.instance_delete(instance_id="externally-deleted")
            with pytest.raises(ResourceNotFound, match="instance not found"):
                execute(stale_delete["value"], "delete")

            instance_connect = _to_store_connect(execute, child)
            instance_delete = _select(execute(instance_connect["value"], "connect"), "delete")
            parent = _select(execute(instance_delete["value"], "delete"), "connection")
            assert parent["value"] == direct
            with pytest.raises(ResourceNotFound, match="instance not found"):
                execute(instance_delete["value"], "delete")

            contexts = execute(control_connect["value"], "connect")
            selected = next(
                item for item in contexts
                if item["object_id"] == "connection"
                and item["value"]["context_id"] == "project"
            )
            context_delete = _select(
                execute(
                    _to_store_connect(execute, selected["value"])["value"],
                    "connect",
                ),
                "delete",
            )
            root = _select(execute(context_delete["value"], "delete"), "connection")
            assert root["value"] == capability
            with pytest.raises(ResourceNotFound, match="context not found"):
                execute(context_delete["value"], "delete")
        finally:
            _cleanup(config)


def test_store_discovery_preserves_invalid_and_stale_authority(tmp_path: Path) -> None:
    from roba import TransportError

    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    config = _config(tmp_path, "authority")
    try:
        first = _start_capability(execute, config)
        target = _to_store_connect(execute, first)["value"]
        with pytest.raises(TransportError):
            execute({**target, "control_token": "invalid-control-token"}, "connect")
        running = execute(_to_daemon_connect(execute, first)["value"], "connect")
        execute(_select(running, "stop")["value"], "stop")
        second = _start_capability(execute, config)
        assert hashlib.sha256(str(second["control_token"]).encode()).digest() != (
            hashlib.sha256(str(first["control_token"]).encode()).digest()
        )
        with pytest.raises(TransportError):
            execute(target, "connect")
    finally:
        _cleanup(config)


def test_store_discovery_enforces_context_read_authority(tmp_path: Path) -> None:
    from roba import RobaClient, TransportError, create_context

    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    with TemporaryDirectory(prefix="dix-rights-") as raw:
        config = _config(Path(raw), "rights")
        try:
            capability = _start_capability(execute, config)
            context = create_context(context_id="rights",
                                     control=f"unix:{capability['control_socket']}",
                                     control_token=str(capability["control_token"]),
                                     env=_environment(config))
            owner = RobaClient(env={}, timeout=5.0).context(
                locator=str(context.direct_locator), token=context.owner_token
            )
            no_read = owner.token_create(token_id="writer", write=["context"])
            direct = {"context_id": "rights", "context_locator": str(context.direct_locator),
                      "token": str(no_read["token"]), "timeout": 5.0}
            with pytest.raises(TransportError, match="403"):
                execute(_to_store_connect(execute, direct)["value"], "connect")
        finally:
            _cleanup(config)


def test_discovery_delegates_to_native_store_workhorses(tmp_path: Path) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    config = _config(tmp_path, "deleg")
    context_calls: list[str] = []
    delegated = instance.runtime.roba_context

    class RecordingApi:
        def require(self, function_id: str):
            target = delegated.require(function_id)

            def invoke(*args, **kwargs):
                context_calls.append(function_id)
                return target(*args, **kwargs)

            return invoke

    instance.runtime.roba_context = RecordingApi()
    try:
        capability = _start_capability(execute, config)
        execute(_to_store_connect(execute, capability)["value"], "connect")
        assert context_calls == ["native_list"]
    finally:
        _cleanup(config)


def test_domain_blind_consumer_uses_only_closed_store_and_data_references(
    tmp_path: Path,
) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    config = _config(tmp_path, "blind")
    try:
        capability = _start_capability(execute, config)
        consumed: list[tuple[str, str]] = []

        def consume(reference: dict[str, object]) -> list[dict[str, object]]:
            assert tuple(reference) == ("object_id", "description", "value")
            assert isinstance(reference["object_id"], str)
            assert isinstance(reference["description"], str)
            consumed.append((reference["object_id"], reference["description"]))
            return execute(reference["value"], reference["object_id"])

        references = consume(
            {
                "object_id": "connection",
                "description": "Use the supplied connection.",
                "value": capability,
            }
        )
        assert [item["object_id"] for item in references] == [
            "daemon", "store", "data"
        ]
        for target_id in ("store", "data"):
            connected = consume(_select(references, target_id))
            children = consume(_select(connected, "connect"))
            expected = ["create"] if target_id == "store" else []
            assert [item["object_id"] for item in children] == expected
            assert all(
                tuple(item) == ("object_id", "description", "value")
                for item in children
            )
        assert consumed
    finally:
        _cleanup(config)
