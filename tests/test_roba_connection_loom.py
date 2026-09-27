from __future__ import annotations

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


def test_roba_loom_structurally_preserves_capability_connection_until_connect(
    tmp_path: Path,
) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    capability = _capability(tmp_path)

    daemon = execute(capability, "connection")
    assert len(daemon) == 1
    _assert_reference(daemon[0], "daemon")
    assert daemon[0]["value"] == {**capability, "target": "daemon"}

    connect = execute(daemon[0]["value"], "daemon")
    assert len(connect) == 1
    _assert_reference(connect[0], "connect")
    assert connect[0]["value"] == {**capability, "target": "daemon"}
    assert not Path(str(capability["runtime_root"])).exists()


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
