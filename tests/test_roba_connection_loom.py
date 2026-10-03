from __future__ import annotations

import hashlib
from pathlib import Path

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


def _context_target(tmp_path: Path) -> dict[str, object]:
    return {
        **_capability(tmp_path),
        "target": "context",
        "context_id": "alpha",
        "context_name": "Alpha",
        "context_locator": f"unix:{tmp_path / 'contexts' / 'alpha.sock'}",
        "context_created_at": "2026-09-28T00:00:00Z",
        "context_updated_at": "2026-09-28T00:00:01Z",
    }


def _assert_reference(reference: dict[str, object], object_id: str) -> None:
    assert tuple(reference) == ("object_id", "description", "value")
    assert reference["object_id"] == object_id
    assert isinstance(reference["description"], str) and reference["description"]


def test_roba_loom_structurally_preserves_basic_connection_until_connect(tmp_path: Path) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    config = _config(tmp_path)

    assert {item.id for item in instance.api.functions()} == {"execute"}
    entry = execute(config)
    assert len(entry) == 1
    _assert_reference(entry[0], "connection")
    assert entry[0]["value"] == config

    daemon = execute(entry[0]["value"], entry[0]["object_id"])
    assert len(daemon) == 1
    _assert_reference(daemon[0], "daemon")
    target = {**config, "target": "daemon"}
    assert daemon[0]["value"] == target

    connect = execute(daemon[0]["value"], daemon[0]["object_id"])
    assert len(connect) == 1
    _assert_reference(connect[0], "connect")
    assert connect[0]["value"] == target
    assert not Path(str(config["runtime_root"])).exists()
    assert not Path(str(config["logs_root"])).exists()


def test_roba_loom_accepts_closed_reference_keys_in_any_order(tmp_path: Path) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    config = _config(tmp_path)
    reference = {
        "value": config,
        "description": "Reordered closed reference",
        "object_id": "connection",
    }

    class ReorderedLoom:
        def require(self, function_id: str):
            assert function_id == "execute"
            return lambda _value, _object_id=None: [reference]

    instance.runtime.loom = ReorderedLoom()

    assert instance.api.require("execute")(config) == [reference]


def test_roba_loom_structurally_preserves_capability_connection_until_connect(
    tmp_path: Path,
) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    capability = _capability(tmp_path)

    targets = execute(capability, "connection")
    assert [item["object_id"] for item in targets] == ["daemon", "control"]
    daemon, control = targets
    _assert_reference(daemon, "daemon")
    _assert_reference(control, "control")
    assert daemon["value"] == {**capability, "target": "daemon"}
    assert control["value"] == {**capability, "target": "control"}

    connect = execute(daemon["value"], "daemon")
    assert len(connect) == 1
    _assert_reference(connect[0], "connect")
    assert connect[0]["value"] == {**capability, "target": "daemon"}

    control_connect = execute(control["value"], control["object_id"])
    assert len(control_connect) == 1
    _assert_reference(control_connect[0], "connect")
    assert control_connect[0]["value"] == {**capability, "target": "control"}
    assert not Path(str(capability["runtime_root"])).exists()


def test_roba_loom_basic_connection_cannot_force_control_target(tmp_path: Path) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    config = _config(tmp_path)

    assert [item["object_id"] for item in execute(config, "connection")] == ["daemon"]
    with pytest.raises(Exception, match="capability connection"):
        execute({**config, "target": "control"}, "control")
    with pytest.raises(Exception, match="capability connection"):
        execute({**config, "target": "control"}, "connect")
    assert not Path(str(config["runtime_root"])).exists()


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
def test_roba_loom_control_target_rejects_non_exact_values_before_effect(
    tmp_path: Path,
    change,
) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    capability = _capability(tmp_path)
    target = {**capability, "target": "control"}

    with pytest.raises(ValueError):
        instance.api.require("execute")(change(target), "control")

    assert not Path(str(capability["runtime_root"])).exists()


def test_roba_loom_context_target_is_exact_normalized_and_terminal(tmp_path: Path) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    target = _context_target(tmp_path)

    assert execute(target, "context") == []
    assert not Path(str(target["runtime_root"])).exists()

    for invalid in (
        {key: item for key, item in target.items() if key != "context_name"},
        {**target, "context_id": ""},
        {**target, "context_locator": "id:alpha"},
        {**target, "target": "control"},
        {**target, "extra": True},
    ):
        with pytest.raises(ValueError):
            execute(invalid, "context")


@pytest.mark.parametrize(
    "change",
    [
        lambda value: {key: item for key, item in value.items() if key != "daemon_id"},
        lambda value: {**value, "extra": True},
        lambda value: {**value, "timeout": "5"},
        lambda value: {**value, "pid": 1},
    ],
)
def test_roba_loom_entry_rejects_non_exact_basic_configuration(
    tmp_path: Path,
    change,
) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    config = _config(tmp_path, "invalid-entry")

    with pytest.raises(ValueError):
        instance.api.require("execute")(change(config))

    assert not Path(str(config["runtime_root"])).exists()


@pytest.mark.parametrize(
    "value",
    [
        {"daemon_id": "only-one-field"},
        {"daemon_id": "x", "runtime_root": "r", "logs_root": "l", "timeout": 5.0,
         "control_token": "partial"},
        {"daemon_id": "x", "runtime_root": "r", "logs_root": "l", "timeout": 5.0,
         "pid": True, "daemon_socket": "d", "control_socket": "c",
         "control_token": "t"},
    ],
)
def test_roba_loom_connection_rejects_missing_mixed_or_wrong_variant(
    tmp_path: Path,
    value: dict[str, object],
) -> None:
    _modules, _compositions, instance = _graph(tmp_path)

    with pytest.raises(ValueError):
        instance.api.require("execute")(value, "connection")


def test_roba_loom_daemon_target_rejects_missing_wrong_or_additional_marker(
    tmp_path: Path,
) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    config = _config(tmp_path)

    with pytest.raises(Exception, match="target"):
        execute(config, "daemon")
    with pytest.raises(Exception, match="target"):
        execute({**config, "target": "context"}, "daemon")
    with pytest.raises(ValueError):
        execute({**config, "target": "daemon", "context_id": "forbidden"}, "daemon")


def _select(references: list[dict[str, object]], object_id: str) -> dict[str, object]:
    matches = [item for item in references if item.get("object_id") == object_id]
    assert len(matches) == 1
    return matches[0]


def _environment(config: dict[str, object]) -> dict[str, str]:
    import os

    return {
        **{key: value for key, value in os.environ.items() if not key.startswith("ROBA_")},
        "ROBA_RUNTIME_ROOT": str(config["runtime_root"]),
        "ROBA_LOGS_ROOT": str(config["logs_root"]),
    }


def _cleanup(config: dict[str, object]) -> None:
    import shutil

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


def _to_connect(execute, connection: dict[str, object]) -> dict[str, object]:
    daemon = _select(execute(connection, "connection"), "daemon")
    return _select(execute(daemon["value"], daemon["object_id"]), "connect")


def _start_capability(execute, config: dict[str, object]) -> dict[str, object]:
    connection = _select(execute(config), "connection")
    connect = _to_connect(execute, connection["value"])
    stopped = execute(connect["value"], connect["object_id"])
    started = execute(_select(stopped, "start")["value"], "start")
    value = _select(started, "connection")["value"]
    assert isinstance(value, dict)
    return value


def _control_connect(execute, connection: dict[str, object]) -> dict[str, object]:
    control = _select(execute(connection, "connection"), "control")
    return _select(execute(control["value"], control["object_id"]), "connect")


def test_real_roba_connection_loom_traverses_canonical_lifecycle(tmp_path: Path) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    config = _config(tmp_path, "life")
    try:
        base = _select(execute(config), "connection")
        connect = _to_connect(execute, base["value"])
        assert set(connect["value"]) == set(config) | {"target"}
        stopped_offers = execute(connect["value"], connect["object_id"])
        assert [item["object_id"] for item in stopped_offers] == ["start"]
        assert stopped_offers[0]["value"] == config

        started = execute(stopped_offers[0]["value"], "start")
        capability = _select(started, "connection")
        value = capability["value"]
        assert isinstance(value, dict)
        assert set(value) == set(config) | {
            "pid", "daemon_socket", "control_socket", "control_token"
        }
        assert Path(str(value["daemon_socket"])).is_socket()
        assert Path(str(value["control_socket"])).is_socket()
        token = value["control_token"]
        assert isinstance(token, str) and len(token) > 32

        running_connect = _to_connect(execute, value)
        assert running_connect["value"] == {**value, "target": "daemon"}
        running_offers = execute(running_connect["value"], "connect")
        assert [item["object_id"] for item in running_offers] == ["status", "stop"]
        assert all(item["value"] == config for item in running_offers)

        status = execute(_select(running_offers, "status")["value"], "status")
        status_value = _select(status, "daemon_status")["value"]
        assert isinstance(status_value, dict)
        assert status_value["daemon_id"] == config["daemon_id"]
        assert status_value["pid"] == value["pid"]

        stopped = execute(_select(running_offers, "stop")["value"], "stop")
        fresh_base = _select(stopped, "connection")
        assert fresh_base["value"] == config
        assert not ({"pid", "daemon_socket", "control_socket", "control_token"} &
                    set(fresh_base["value"]))
        assert [item["object_id"] for item in execute(
            _to_connect(execute, fresh_base["value"])["value"], "connect"
        )] == ["start"]
        assert token not in (
            Path(str(config["logs_root"])) / "daemons" / f"{config['daemon_id']}.log"
        ).read_text(errors="ignore")
    finally:
        _cleanup(config)


def test_control_discovery_projects_sorted_closed_context_references(
    tmp_path: Path,
) -> None:
    _modules, compositions, _instance = _graph(tmp_path)
    discovery = compositions.create_instance(
        CompositionInstanceSpec(
            "control_discovery",
            "dix/roba/loom_control_discovery",
            {},
            tmp_path,
        ),
        owner_scope_id="discovery",
    )
    target = {**_capability(tmp_path), "target": "control"}
    metadata = [
        {
            "id": "zeta",
            "name": "Zeta",
            "socket": str(tmp_path / "contexts" / "zeta.sock"),
            "created_at": "2026-09-28T00:00:02Z",
            "updated_at": "2026-09-28T00:00:03Z",
            "future": "must-not-leak",
        },
        {
            "id": "alpha",
            "name": "Alpha",
            "socket": str(tmp_path / "contexts" / "alpha.sock"),
            "created_at": "2026-09-28T00:00:00Z",
            "updated_at": "2026-09-28T00:00:01Z",
        },
    ]
    counts = {"context": 0, "reference": 0}

    class RecordingApi:
        def __init__(self, api, name: str) -> None:
            self.api = api
            self.name = name

        def require(self, function_id: str):
            selected = self.api.require(function_id)

            def recorded(value):
                counts[self.name] += 1
                return selected(value)

            return recorded

    discovery.runtime._contexts = lambda _target: metadata
    discovery.runtime.context_target = RecordingApi(
        discovery.runtime.context_target,
        "context",
    )
    discovery.runtime.object_reference = RecordingApi(
        discovery.runtime.object_reference,
        "reference",
    )

    references = discovery.api.require("execute")(target)

    assert [item["object_id"] for item in references] == ["context", "context"]
    assert [item["value"]["context_id"] for item in references] == ["alpha", "zeta"]
    assert counts == {"context": 2, "reference": 2}
    expected_fields = set(_capability(tmp_path)) | {
        "target",
        "context_id",
        "context_name",
        "context_locator",
        "context_created_at",
        "context_updated_at",
    }
    for reference in references:
        _assert_reference(reference, "context")
        value = reference["value"]
        assert isinstance(value, dict)
        assert set(value) == expected_fields
        assert value["target"] == "context"
        assert str(value["context_locator"]).startswith("unix:/")
        assert str(value["context_id"]) in str(reference["description"])
        assert "future" not in value


@pytest.mark.parametrize("missing", ["id", "name", "socket", "created_at", "updated_at"])
def test_control_discovery_rejects_incomplete_native_metadata(
    tmp_path: Path,
    missing: str,
) -> None:
    _modules, compositions, _instance = _graph(tmp_path)
    discovery = compositions.create_instance(
        CompositionInstanceSpec(
            f"control_discovery_{missing}",
            "dix/roba/loom_control_discovery",
            {},
            tmp_path,
        ),
        owner_scope_id="invalid-discovery",
    )
    metadata = {
        "id": "alpha",
        "name": "Alpha",
        "socket": str(tmp_path / "contexts" / "alpha.sock"),
        "created_at": "2026-09-28T00:00:00Z",
        "updated_at": "2026-09-28T00:00:01Z",
    }
    del metadata[missing]
    discovery.runtime._contexts = lambda _target: [metadata]

    with pytest.raises(ValueError, match=missing):
        discovery.api.require("execute")({**_capability(tmp_path), "target": "control"})


def test_real_control_discovery_handles_empty_and_multiple_contexts(tmp_path: Path) -> None:
    from tempfile import TemporaryDirectory

    from roba import RobaClient

    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    with TemporaryDirectory(prefix="dix-control-") as raw:
        config = _config(Path(raw), "contexts")
        try:
            capability = _start_capability(execute, config)
            connect = _control_connect(execute, capability)
            assert execute(connect["value"], connect["object_id"]) == []

            environment = _environment(config)
            control = RobaClient(env=environment, timeout=float(config["timeout"])).control(
                locator=f"unix:{capability['control_socket']}",
                token=str(capability["control_token"]),
            )
            control.context_create(context_id="zeta", name="Zeta")
            control.context_create(context_id="alpha", name="Alpha")

            references = execute(connect["value"], connect["object_id"])
            assert [item["object_id"] for item in references] == ["context", "context"]
            assert [item["value"]["context_id"] for item in references] == ["alpha", "zeta"]
            for reference in references:
                _assert_reference(reference, "context")
                value = reference["value"]
                assert isinstance(value, dict)
                assert hashlib.sha256(str(value["control_token"]).encode()).digest() == (
                    hashlib.sha256(str(capability["control_token"]).encode()).digest()
                )
                assert Path(str(value["context_locator"])[len("unix:"):]).is_socket()
                assert not {
                    "owner_token",
                    "state",
                    "instances",
                    "tokens",
                    "sockets",
                    "access",
                } & set(value)
            assert execute(references[0]["value"], references[0]["object_id"]) == []
        finally:
            _cleanup(config)


def test_control_discovery_does_not_hide_invalid_unreachable_or_stale_authority(
    tmp_path: Path,
) -> None:
    from roba import TransportError

    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    config = _config(tmp_path, "authority")
    try:
        first = _start_capability(execute, config)
        target = _control_connect(execute, first)["value"]

        with pytest.raises(TransportError):
            execute({**target, "control_token": "invalid-control-token"}, "connect")
        with pytest.raises(TransportError):
            execute(
                {**target, "control_socket": str(tmp_path / "absent-control.sock")},
                "connect",
            )

        running = execute(_to_connect(execute, first)["value"], "connect")
        execute(_select(running, "stop")["value"], "stop")
        second = _start_capability(execute, config)
        assert hashlib.sha256(str(second["control_token"]).encode()).digest() != (
            hashlib.sha256(str(first["control_token"]).encode()).digest()
        )

        with pytest.raises(TransportError):
            execute(target, "connect")
    finally:
        _cleanup(config)


def test_connect_and_lifecycle_calls_delegate_only_configuration_to_daemon_loom(
    tmp_path: Path,
) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    config = _config(tmp_path, "deleg")
    calls: list[tuple[object, object]] = []
    delegated = instance.runtime.daemon_loom

    class RecordingApi:
        def require(self, function_id: str):
            target = delegated.require(function_id)
            if function_id != "execute":
                return target

            def invoke(value, object_id=None):
                calls.append((value, object_id))
                return target(value, object_id)

            return invoke

    instance.runtime.daemon_loom = RecordingApi()
    try:
        connect = _to_connect(execute, execute(config)[0]["value"])
        start = _select(execute(connect["value"], "connect"), "start")
        connection = _select(execute(start["value"], "start"), "connection")
        running = execute(_to_connect(execute, connection["value"])["value"], "connect")
        execute(_select(running, "status")["value"], "status")
        execute(_select(running, "stop")["value"], "stop")

        assert [object_id for _value, object_id in calls] == [
            "daemon", "start", "daemon", "status", "stop"
        ]
        assert all(value == config for value, _object_id in calls)
    finally:
        _cleanup(config)


def test_stale_connection_loom_start_does_not_replace_external_daemon(tmp_path: Path) -> None:
    from roba import daemon_status, start_daemon, stop_daemon

    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    config = _config(tmp_path, "ss")
    environment = _environment(config)
    connect = _to_connect(execute, execute(config)[0]["value"])
    start = _select(execute(connect["value"], "connect"), "start")
    external = start_daemon(str(config["daemon_id"]), env=environment)
    try:
        with pytest.raises(Exception, match="start selection is stale") as captured:
            execute(start["value"], "start")
        assert type(captured.value).__name__ == "DaemonLoomStateError"
        assert daemon_status(
            daemon=f"id:{config['daemon_id']}", env=environment
        )["pid"] == external.pid
    finally:
        stop_daemon(daemon=f"id:{config['daemon_id']}", env=environment)
        _cleanup(config)


@pytest.mark.parametrize("selected_id", ["status", "stop"])
def test_stale_connection_loom_running_selection_has_no_second_effect(
    tmp_path: Path,
    selected_id: str,
) -> None:
    from roba import resolve_daemon_locator, stop_daemon

    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    config = _config(tmp_path, f"s{selected_id}")
    environment = _environment(config)
    try:
        connect = _to_connect(execute, execute(config)[0]["value"])
        start = _select(execute(connect["value"], "connect"), "start")
        connection = _select(execute(start["value"], "start"), "connection")
        running_connect = _to_connect(execute, connection["value"])
        selected = _select(execute(running_connect["value"], "connect"), selected_id)
        stop_daemon(daemon=f"id:{config['daemon_id']}", env=environment)

        with pytest.raises(Exception, match=f"{selected_id} selection is stale") as captured:
            execute(selected["value"], selected_id)
        assert type(captured.value).__name__ == "DaemonLoomStateError"
        assert not resolve_daemon_locator(
            f"id:{config['daemon_id']}", env=environment
        ).socket.exists()
    finally:
        _cleanup(config)


def test_connection_loom_preserves_ambiguous_and_unreachable_runtime_errors(
    tmp_path: Path,
) -> None:
    from roba import resolve_daemon_locator

    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")

    ambiguous = _config(tmp_path / "a", "a")
    runtime = Path(str(ambiguous["runtime_root"])) / "daemons" / str(ambiguous["daemon_id"])
    runtime.mkdir(parents=True)
    connect = _to_connect(execute, execute(ambiguous)[0]["value"])
    with pytest.raises(Exception, match="runtime exists without daemon endpoint") as captured:
        execute(connect["value"], "connect")
    assert type(captured.value).__name__ == "DaemonLoomStateError"
    _cleanup(ambiguous)

    unreachable = _config(tmp_path / "u", "u")
    endpoint = resolve_daemon_locator(
        f"id:{unreachable['daemon_id']}", env=_environment(unreachable)
    ).socket
    endpoint.parent.mkdir(parents=True)
    endpoint.touch()
    connect = _to_connect(execute, execute(unreachable)[0]["value"])
    try:
        with pytest.raises(Exception, match="request failed") as captured:
            execute(connect["value"], "connect")
        assert type(captured.value).__name__ == "CoreRuntimeError"
        assert "request failed" in str(captured.value)
    finally:
        _cleanup(unreachable)


def _blind_consumer(execute, seed: object) -> tuple[list[str], dict[str, object]]:
    trace: list[str] = []

    def choose(references: list[dict[str, object]], object_id: str) -> dict[str, object]:
        assert all(tuple(item) == ("object_id", "description", "value") for item in references)
        selected = _select(references, object_id)
        trace.append(str(selected["object_id"]))
        return selected

    connection = choose(execute(seed), "connection")
    daemon = choose(execute(connection["value"], connection["object_id"]), "daemon")
    connect = choose(execute(daemon["value"], daemon["object_id"]), "connect")
    start = choose(execute(connect["value"], connect["object_id"]), "start")
    connection = choose(execute(start["value"], start["object_id"]), "connection")
    daemon = choose(execute(connection["value"], connection["object_id"]), "daemon")
    connect = choose(execute(daemon["value"], daemon["object_id"]), "connect")
    running = execute(connect["value"], connect["object_id"])
    status = choose(running, "status")
    choose(execute(status["value"], status["object_id"]), "daemon_status")
    stop = choose(running, "stop")
    connection = choose(execute(stop["value"], stop["object_id"]), "connection")
    return trace, connection


def test_domain_blind_consumer_uses_only_closed_reference_contract(tmp_path: Path) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    config = _config(tmp_path, "blind")
    try:
        trace, stopped = _blind_consumer(instance.api.require("execute"), config)
        assert trace == [
            "connection", "daemon", "connect", "start", "connection", "daemon",
            "connect", "status", "daemon_status", "stop", "connection",
        ]
        assert stopped["value"] == config
    finally:
        _cleanup(config)


def _reference_only_control_consumer(
    execute,
    capability: dict[str, object],
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    def closed(references: list[dict[str, object]]) -> list[dict[str, object]]:
        assert all(tuple(item) == ("object_id", "description", "value") for item in references)
        return references

    targets = closed(execute(capability, "connection"))
    control = _select(targets, "control")
    connect = _select(
        closed(execute(control["value"], control["object_id"])),
        "connect",
    )
    contexts = closed(execute(connect["value"], connect["object_id"]))
    assert [item["object_id"] for item in contexts] == ["context", "context"]
    terminal = closed(execute(contexts[0]["value"], contexts[0]["object_id"]))
    return contexts, terminal


def test_reference_only_consumer_follows_multiple_control_results(tmp_path: Path) -> None:
    from tempfile import TemporaryDirectory

    from roba import RobaClient

    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    with TemporaryDirectory(prefix="dix-blind-") as raw:
        config = _config(Path(raw), "blind-contexts")
        try:
            capability = _start_capability(execute, config)
            control = RobaClient(
                env=_environment(config),
                timeout=float(config["timeout"]),
            ).control(
                locator=f"unix:{capability['control_socket']}",
                token=str(capability["control_token"]),
            )
            control.context_create(context_id="zeta", name="Zeta")
            control.context_create(context_id="alpha", name="Alpha")

            references, terminal = _reference_only_control_consumer(execute, capability)

            assert [item["value"]["context_id"] for item in references] == [
                "alpha",
                "zeta",
            ]
            assert terminal == []
        finally:
            _cleanup(config)
