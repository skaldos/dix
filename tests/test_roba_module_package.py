from __future__ import annotations

import subprocess
import sys
import tarfile
import tomllib
import zipfile
from email.parser import BytesParser
from pathlib import Path

from dix.core import ModuleComponent, create_core_component_registry
from dix.modules import first_party_module_path

REPOSITORY = Path(__file__).resolve().parents[1]
ROBA_MODULE = REPOSITORY / "modules" / "dix" / "roba"
EXPECTED_COMPOSITIONS = {
    "dix/roba/config",
    "dix/roba/context",
    "dix/roba/context_access",
    "dix/roba/control",
    "dix/roba/daemon",
    "dix/roba/data",
    "dix/roba/instance",
    "dix/roba/loom",
    "dix/roba/socket",
    "dix/roba/state",
    "dix/roba/token",
}
EXPECTED_LOOM_RUNTIME_SUPPORT = {
    "__init__.py",
    "shared.py",
    "connection.py",
    "daemon.py",
    "store.py",
    "data.py",
    "connections.py",
}


def _module_files() -> set[str]:
    return {
        path.relative_to(REPOSITORY / "modules").as_posix()
        for path in ROBA_MODULE.rglob("*")
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc"
    }


def test_roba_module_is_explicitly_resolvable_from_source() -> None:
    assert first_party_module_path("dix/roba") == ROBA_MODULE.resolve()


def test_roba_loom_runtime_support_is_complete_in_source() -> None:
    support = ROBA_MODULE / "compositions" / "loom" / "runtime_support"
    assert {path.name for path in support.glob("*.py")} == EXPECTED_LOOM_RUNTIME_SUPPORT


def test_roba_module_loads_exactly_the_reduced_composition_inventory() -> None:
    registry = create_core_component_registry()
    modules = registry.require("module", ModuleComponent)
    for module_id in ("dix/state", "dix/cli", "dix/norn", "dix/roba"):
        modules.load_module(first_party_module_path(module_id), module_id=module_id)

    descriptor = next(
        item for item in modules.module_descriptors() if item.id == "dix/roba"
    )
    assert set(descriptor.composition_ids) == EXPECTED_COMPOSITIONS
    assert len(descriptor.composition_ids) == 11

    loom_specs = list(ROBA_MODULE.rglob("loom.toml"))
    assert loom_specs == [ROBA_MODULE / "compositions" / "loom" / "loom.toml"]
    with loom_specs[0].open("rb") as handle:
        loom = tomllib.load(handle)
    assert set(loom["objects"]) == {
        "connection",
        "daemon",
        "store",
        "data",
        "connections",
        "connect",
        "token",
        "socket",
        "create_token",
        "create_socket",
        "create",
        "delete",
        "list",
        "read",
        "write",
        "keys",
        "value",
        "deleted",
        "start",
        "status",
        "daemon_status",
        "stop",
    }
    assert "control" not in loom["objects"]
    assert "context" not in loom["objects"]
    assert not {
        "token_access", "socket_access", "token_delete", "socket_delete",
        "principal_delete", "acl",
    } & set(loom["objects"])


def test_roba_wheel_contains_the_complete_first_party_module_and_optional_extra(tmp_path: Path) -> None:
    output = tmp_path / "wheel"
    subprocess.run(
        ["uv", "build", "--wheel", "--no-sources", "--out-dir", str(output)],
        cwd=REPOSITORY,
        check=True,
        text=True,
        capture_output=True,
    )
    wheel = next(output.glob("*.whl"))
    with zipfile.ZipFile(wheel) as archive:
        names = set(archive.namelist())
        metadata_name = next(name for name in names if name.endswith(".dist-info/METADATA"))
        metadata = BytesParser().parsebytes(archive.read(metadata_name))
    expected_module_files = {
        f"dix/_modules/{relative}" for relative in _module_files()
    }
    assert expected_module_files <= names
    assert {
        f"dix/_modules/dix/roba/compositions/loom/runtime_support/{name}"
        for name in EXPECTED_LOOM_RUNTIME_SUPPORT
    } <= names
    assert {
        "dix/_modules/dix/roba/compositions/loom/connection/capability/model.toml",
        "dix/_modules/dix/roba/compositions/loom/connection/control_context/model.toml",
        "dix/_modules/dix/roba/compositions/loom/connection/direct_context/model.toml",
        "dix/_modules/dix/roba/compositions/loom/connection/instance/model.toml",
        "dix/_modules/dix/roba/compositions/loom/connection/socket_context/model.toml",
        "dix/_modules/dix/roba/compositions/loom/connection/socket_instance/strand.toml",
        "dix/_modules/dix/roba/compositions/loom/connections/create/socket/context/model.toml",
        "dix/_modules/dix/roba/compositions/loom/connections/create/socket/instance/strand.toml",
        "dix/_modules/dix/roba/compositions/loom/connections/create/token/context/strand.toml",
        "dix/_modules/dix/roba/compositions/loom/connections/create/token/instance/model.toml",
        "dix/_modules/dix/roba/compositions/loom/connections/operations.knot.toml",
        "dix/_modules/dix/roba/compositions/loom/connections/socket/record/model.toml",
        "dix/_modules/dix/roba/compositions/loom/connections/socket/target/strand.toml",
        "dix/_modules/dix/roba/compositions/loom/connections/token/model.toml",
        "dix/_modules/dix/roba/compositions/loom/connections/target/strand.toml",
        "dix/_modules/dix/roba/compositions/loom/daemon/operations.knot.toml",
        "dix/_modules/dix/roba/compositions/loom/data/context/delete/model.toml",
        "dix/_modules/dix/roba/compositions/loom/data/context/list/strand.toml",
        "dix/_modules/dix/roba/compositions/loom/data/context/read/model.toml",
        "dix/_modules/dix/roba/compositions/loom/data/context/write/strand.toml",
        "dix/_modules/dix/roba/compositions/loom/data/instance/delete/strand.toml",
        "dix/_modules/dix/roba/compositions/loom/data/instance/list/model.toml",
        "dix/_modules/dix/roba/compositions/loom/data/instance/read/strand.toml",
        "dix/_modules/dix/roba/compositions/loom/data/instance/write/model.toml",
        "dix/_modules/dix/roba/compositions/loom/data/socket_context/read/model.toml",
        "dix/_modules/dix/roba/compositions/loom/data/socket_context/write/strand.toml",
        "dix/_modules/dix/roba/compositions/loom/data/socket_instance/delete/model.toml",
        "dix/_modules/dix/roba/compositions/loom/data/socket_instance/list/strand.toml",
        "dix/_modules/dix/roba/compositions/loom/data/deleted/strand.toml",
        "dix/_modules/dix/roba/compositions/loom/data/keys/strand.toml",
        "dix/_modules/dix/roba/compositions/loom/data/operations.knot.toml",
        "dix/_modules/dix/roba/compositions/loom/data/request/strand.toml",
        "dix/_modules/dix/roba/compositions/loom/data/target/strand.toml",
        "dix/_modules/dix/roba/compositions/loom/data/value/strand.toml",
        "dix/_modules/dix/roba/compositions/loom/loom.toml",
        "dix/_modules/dix/roba/compositions/loom/store/context/create/model.toml",
        "dix/_modules/dix/roba/compositions/loom/store/context/delete/strand.toml",
        "dix/_modules/dix/roba/compositions/loom/store/instance/create/model.toml",
        "dix/_modules/dix/roba/compositions/loom/store/instance/delete/strand.toml",
        "dix/_modules/dix/roba/compositions/loom/store/socket_instance/create/model.toml",
        "dix/_modules/dix/roba/compositions/loom/store/socket_instance/delete/strand.toml",
        "dix/_modules/dix/roba/compositions/loom/store/operations.knot.toml",
        "dix/_modules/dix/roba/compositions/loom/store/request/strand.toml",
        "dix/_modules/dix/roba/compositions/loom/store/target/strand.toml",
    } <= names
    assert not {
        "dix/_modules/dix/roba/compositions/loom/control/target/strand.toml",
        "dix/_modules/dix/roba/compositions/loom/context/target/model.toml",
    } & names
    assert not any("/manager/" in name or "/management/" in name for name in names)
    assert not any(
        forbidden in name
        for name in names
        for forbidden in ("data_scope", "data_connection", "key_connection")
    )
    assert "roba" in metadata.get_all("Provides-Extra", [])
    requirements = metadata.get_all("Requires-Dist", [])
    for name in ("roba", "pydantic", "typer", "click"):
        assert any(item.startswith(name) and "extra == 'roba'" in item for item in requirements)


def test_roba_sdist_contains_every_nested_module_artifact(tmp_path: Path) -> None:
    output = tmp_path / "sdist"
    subprocess.run(
        ["uv", "build", "--sdist", "--no-sources", "--out-dir", str(output)],
        cwd=REPOSITORY,
        check=True,
        text=True,
        capture_output=True,
    )
    archive_path = next(output.glob("*.tar.gz"))
    with tarfile.open(archive_path, "r:gz") as archive:
        names = set(archive.getnames())

    for relative in _module_files():
        suffix = f"/modules/{relative}"
        assert any(name.endswith(suffix) for name in names), relative
    for name in EXPECTED_LOOM_RUNTIME_SUPPORT:
        assert any(
            item.endswith(
                f"/modules/dix/roba/compositions/loom/runtime_support/{name}"
            )
            for item in names
        )
    assert not any(
        forbidden in name
        for name in names
        for forbidden in ("data_scope", "data_connection", "key_connection")
    )


def test_wheel_installed_roba_module_runs_against_the_fixed_local_roba_wheel(tmp_path: Path) -> None:
    verify = REPOSITORY / "examples" / "launchers" / "verify_dix_roba_wheel.py"
    completed = subprocess.run(
        [sys.executable, str(verify), str(tmp_path / "verify")],
        cwd=REPOSITORY,
        text=True,
        capture_output=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    assert "wheel-roba-module=ok" in completed.stdout
