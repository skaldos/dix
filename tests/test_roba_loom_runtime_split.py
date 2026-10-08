from __future__ import annotations

import ast
import subprocess
import sys
import tomllib
from pathlib import Path

from dix.core import CompositionComponent, ModuleComponent, create_core_component_registry
from dix.core.composition import CompositionInstanceSpec
from dix.modules import first_party_module_path

REPOSITORY = Path(__file__).resolve().parents[1]
LOOM_ROOT = REPOSITORY / "modules" / "dix" / "roba" / "compositions" / "loom"
BASE_COMMIT = "cffb68c0f8d19d7874b89e632058a9120ea770d0"
SUPPORT_MODULES = {
    "runtime_support",
    "runtime_support.shared",
    "runtime_support.connection",
    "runtime_support.daemon",
    "runtime_support.store",
    "runtime_support.data",
    "runtime_support.connections",
}


def _git_bytes(relative_path: str) -> bytes:
    return subprocess.run(
        ["git", "show", f"{BASE_COMMIT}:{relative_path}"],
        cwd=REPOSITORY,
        check=True,
        capture_output=True,
    ).stdout


def _runtime_functions(source: bytes) -> dict[str, ast.FunctionDef]:
    tree = ast.parse(source)
    runtime = next(
        item
        for item in tree.body
        if isinstance(item, ast.ClassDef) and item.name == "Runtime"
    )
    return {
        item.name: item
        for item in runtime.body
        if isinstance(item, ast.FunctionDef)
    }


def test_roba_loom_declarative_contract_is_byte_identical_to_base() -> None:
    relative_root = LOOM_ROOT.relative_to(REPOSITORY).as_posix()
    base_paths = subprocess.run(
        ["git", "ls-tree", "-r", "--name-only", BASE_COMMIT, relative_root],
        cwd=REPOSITORY,
        check=True,
        text=True,
        capture_output=True,
    ).stdout.splitlines()
    base_tomls = sorted(path for path in base_paths if path.endswith(".toml"))
    current_tomls = sorted(
        path.relative_to(REPOSITORY).as_posix() for path in LOOM_ROOT.rglob("*.toml")
    )

    assert current_tomls == base_tomls
    for relative_path in current_tomls:
        assert (REPOSITORY / relative_path).read_bytes() == _git_bytes(relative_path)

    current_composition = tomllib.loads(
        (LOOM_ROOT / "composition.toml").read_text()
    )
    base_composition = tomllib.loads(
        _git_bytes(f"{relative_root}/composition.toml").decode()
    )
    assert list(current_composition["functions"]) == list(base_composition["functions"])
    assert len(current_composition["functions"]) == 39

    current_loom = tomllib.loads((LOOM_ROOT / "loom.toml").read_text())
    base_loom = tomllib.loads(_git_bytes(f"{relative_root}/loom.toml").decode())
    assert list(current_loom["objects"]) == list(base_loom["objects"])
    assert current_loom == base_loom


def test_roba_loom_runtime_keeps_every_exposed_method_signature() -> None:
    composition = tomllib.loads((LOOM_ROOT / "composition.toml").read_text())
    exposed = list(composition["functions"])
    relative_runtime = (
        LOOM_ROOT / "runtime.py"
    ).relative_to(REPOSITORY).as_posix()
    base_functions = _runtime_functions(_git_bytes(relative_runtime))
    current_functions = _runtime_functions((LOOM_ROOT / "runtime.py").read_bytes())

    assert len(exposed) == 39
    assert set(exposed) <= set(current_functions)
    for function_id in exposed:
        before = base_functions[function_id]
        after = current_functions[function_id]
        assert ast.dump(after.args, include_attributes=False) == ast.dump(
            before.args, include_attributes=False
        )
        assert ast.dump(after.returns, include_attributes=False) == ast.dump(
            before.returns, include_attributes=False
        )


def test_real_loader_removes_runtime_and_all_package_local_support_modules(
    tmp_path: Path,
) -> None:
    registry = create_core_component_registry()
    modules = registry.require("module", ModuleComponent)
    compositions = registry.require("composition", CompositionComponent)
    module_ids = ("dix/state", "dix/cli", "dix/norn", "dix/roba")
    instance_created = False
    loaded_ids: list[str] = []
    runtime_prefix = ""
    try:
        for module_id in module_ids:
            modules.load_module(first_party_module_path(module_id), module_id=module_id)
            loaded_ids.append(module_id)
        instance = compositions.create_instance(
            CompositionInstanceSpec("loom", "dix/roba/loom", {}, tmp_path),
            owner_scope_id="runtime-split-test",
        )
        instance_created = True
        runtime_prefix = instance.runtime.__class__.__module__
        active_support = {
            name.removeprefix(f"{runtime_prefix}.")
            for name in sys.modules
            if name.startswith(f"{runtime_prefix}.runtime_support")
        }
        assert active_support == SUPPORT_MODULES

        compositions.destroy_instance("runtime-split-test", "loom")
        instance_created = False
        for module_id in reversed(loaded_ids):
            modules.unload_module(module_id)
        loaded_ids.clear()

        assert runtime_prefix not in sys.modules
        assert not any(name.startswith(f"{runtime_prefix}.") for name in sys.modules)
    finally:
        if instance_created:
            compositions.destroy_instance("runtime-split-test", "loom")
        for module_id in reversed(loaded_ids):
            modules.unload_module(module_id)
