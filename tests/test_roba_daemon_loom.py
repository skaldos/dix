from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest
from roba import daemon_status, resolve_daemon_locator, start_daemon, stop_daemon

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
        CompositionInstanceSpec("daemon_loom", "dix/roba/daemon_loom", {}, tmp_path),
        owner_scope_id="test",
    )
    return modules, compositions, instance


def _config(tmp_path: Path, daemon_id: str = "loom-proof") -> dict[str, object]:
    return {
        "daemon_id": daemon_id,
        "runtime_root": str(tmp_path / "runtime"),
        "logs_root": str(tmp_path / "logs"),
        "timeout": 5.0,
    }


def _environment(config: dict[str, object]) -> dict[str, str]:
    return {
        **{key: value for key, value in os.environ.items() if not key.startswith("ROBA_")},
        "ROBA_RUNTIME_ROOT": str(config["runtime_root"]),
        "ROBA_LOGS_ROOT": str(config["logs_root"]),
    }


def _cleanup(config: dict[str, object]) -> None:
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


def _select(references: list[dict[str, object]], object_id: str) -> dict[str, object]:
    matches = [item for item in references if item.get("object_id") == object_id]
    assert len(matches) == 1
    return matches[0]


def test_real_daemon_loom_traverses_start_status_stop_and_cleans_up(tmp_path: Path) -> None:
    modules, compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    config = _config(tmp_path)
    try:
        assert {item.id for item in instance.api.functions()} == {
            "execute",
            "materialize_config",
            "materialize_connection",
            "materialize_status",
            "handle_start",
            "handle_status",
            "handle_stop",
        }
        entry = execute(config)
        assert [item["object_id"] for item in entry] == ["daemon"]
        daemon = entry[0]
        stopped_offers = execute(daemon["value"], daemon["object_id"])
        assert [item["object_id"] for item in stopped_offers] == ["start"]

        start = stopped_offers[0]
        started = execute(start["value"], start["object_id"])
        assert [item["object_id"] for item in started] == ["connection"]
        connection = started[0]
        connection_value = connection["value"]
        assert isinstance(connection_value, dict)
        assert connection_value["daemon_id"] == config["daemon_id"]
        assert isinstance(connection_value["pid"], int)
        assert Path(str(connection_value["daemon_socket"])).is_socket()
        assert Path(str(connection_value["control_socket"])).is_socket()
        token = connection_value["control_token"]
        assert isinstance(token, str) and len(token) > 32

        back = execute(connection["value"], connection["object_id"])
        assert [item["object_id"] for item in back] == ["daemon"]
        running_offers = execute(back[0]["value"], back[0]["object_id"])
        assert [item["object_id"] for item in running_offers] == ["status", "stop"]

        status = _select(running_offers, "status")
        statuses = execute(status["value"], status["object_id"])
        assert [item["object_id"] for item in statuses] == ["daemon_status"]
        status_value = statuses[0]["value"]
        assert isinstance(status_value, dict)
        assert status_value["daemon_id"] == config["daemon_id"]
        assert status_value["pid"] == connection_value["pid"]
        assert status_value["contexts"] == 0
        assert execute(statuses[0]["value"], statuses[0]["object_id"]) == []

        stop = _select(running_offers, "stop")
        stopped = execute(stop["value"], stop["object_id"])
        assert [item["object_id"] for item in stopped] == ["daemon"]
        assert stopped[0]["value"] == config
        assert [
            item["object_id"]
            for item in execute(stopped[0]["value"], stopped[0]["object_id"])
        ] == ["start"]
        assert not Path(str(config["runtime_root"])).joinpath(
            "daemons", str(config["daemon_id"])
        ).exists()
        assert token not in (Path(str(config["logs_root"])) / "daemons" /
                             f"{config['daemon_id']}.log").read_text(errors="ignore")
    finally:
        _cleanup(config)
        compositions.destroy_instance("test", "daemon_loom")
        for module_id in ("dix/roba", "dix/norn", "dix/cli", "dix/state"):
            modules.unload_module(module_id)


def test_stale_start_does_not_replace_or_stop_externally_started_daemon(tmp_path: Path) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    config = _config(tmp_path, "stale-start")
    environment = _environment(config)
    daemon = execute(config)[0]
    start = execute(daemon["value"], daemon["object_id"])[0]
    external = start_daemon(str(config["daemon_id"]), env=environment)
    try:
        with pytest.raises(Exception, match="start selection is stale") as captured:
            execute(start["value"], start["object_id"])
        assert type(captured.value).__name__ == "DaemonLoomStateError"
        assert daemon_status(
            daemon=f"id:{config['daemon_id']}", env=environment
        )["pid"] == external.pid
    finally:
        stop_daemon(daemon=f"id:{config['daemon_id']}", env=environment)
        _cleanup(config)


@pytest.mark.parametrize("selected_id", ["status", "stop"])
def test_stale_running_action_after_external_stop_has_no_second_effect(
    tmp_path: Path,
    selected_id: str,
) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    config = _config(tmp_path, f"stale-{selected_id}")
    environment = _environment(config)
    try:
        daemon = execute(config)[0]
        start = execute(daemon["value"], daemon["object_id"])[0]
        connection = execute(start["value"], start["object_id"])[0]
        daemon = execute(connection["value"], connection["object_id"])[0]
        selected = _select(
            execute(daemon["value"], daemon["object_id"]),
            selected_id,
        )
        stop_daemon(daemon=f"id:{config['daemon_id']}", env=environment)

        with pytest.raises(Exception, match=f"{selected_id} selection is stale") as captured:
            execute(selected["value"], selected["object_id"])
        assert type(captured.value).__name__ == "DaemonLoomStateError"
        assert not resolve_daemon_locator(
            f"id:{config['daemon_id']}", env=environment
        ).socket.exists()
    finally:
        _cleanup(config)


def test_existing_runtime_without_endpoint_is_not_misreported_as_stopped(tmp_path: Path) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    config = _config(tmp_path, "ambiguous")
    runtime = Path(str(config["runtime_root"])) / "daemons" / str(config["daemon_id"])
    runtime.mkdir(parents=True)
    daemon = execute(config)[0]
    try:
        with pytest.raises(Exception, match="runtime exists without daemon endpoint") as captured:
            execute(daemon["value"], daemon["object_id"])
        assert type(captured.value).__name__ == "DaemonLoomStateError"
    finally:
        _cleanup(config)


def test_unreachable_existing_endpoint_preserves_native_status_error(tmp_path: Path) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    config = _config(tmp_path, "unreachable")
    environment = _environment(config)
    endpoint = resolve_daemon_locator(
        f"id:{config['daemon_id']}", env=environment
    ).socket
    endpoint.parent.mkdir(parents=True)
    endpoint.touch()
    daemon = execute(config)[0]
    try:
        with pytest.raises(Exception) as captured:
            execute(daemon["value"], daemon["object_id"])
        assert type(captured.value).__name__ == "CoreRuntimeError"
        assert "request failed" in str(captured.value)
    finally:
        _cleanup(config)


def test_daemon_loom_strands_reject_extra_or_wrong_fields_before_effect(tmp_path: Path) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    config = _config(tmp_path, "invalid")

    with pytest.raises(Exception, match="additional_field"):
        execute({**config, "control_token": "must-not-be-input"})
    with pytest.raises(Exception, match="incompatible_type"):
        execute({**config, "timeout": "5"})
    assert not Path(str(config["runtime_root"])).exists()


def test_native_start_failure_remains_visible_and_cleans_partial_runtime(tmp_path: Path) -> None:
    _modules, _compositions, instance = _graph(tmp_path)
    execute = instance.api.require("execute")
    config = _config(tmp_path, "failed-start")
    logs_root = Path(str(config["logs_root"]))
    logs_root.parent.mkdir(parents=True, exist_ok=True)
    logs_root.write_text("not-a-directory")
    daemon = execute(config)[0]
    start = execute(daemon["value"], daemon["object_id"])[0]

    with pytest.raises(OSError):
        execute(start["value"], start["object_id"])

    assert not Path(str(config["runtime_root"])).joinpath(
        "daemons", str(config["daemon_id"])
    ).exists()
