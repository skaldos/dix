from __future__ import annotations

import ast
import sys
import tomllib
from pathlib import Path

from dix.core import CompositionComponent, ModuleComponent, create_core_component_registry
from dix.core.composition import CompositionInstanceSpec
from dix.modules import first_party_module_path

REPOSITORY = Path(__file__).resolve().parents[1]
LOOM_ROOT = REPOSITORY / "modules" / "dix" / "roba" / "compositions" / "loom"
EXPECTED_FUNCTIONS = (
    "execute",
    "handle_daemon",
    "handle_store",
    "handle_data",
    "handle_connections",
    "handle_create_token",
    "handle_create_socket",
    "handle_data_list",
    "handle_data_read",
    "handle_data_write",
    "handle_data_delete",
    "handle_start",
    "handle_status",
    "handle_stop",
    "handle_context_create",
    "handle_context_delete",
    "handle_instance_create",
    "handle_instance_delete",
    "materialize_connection",
    "materialize_daemon_target",
    "materialize_store_target",
    "materialize_data_target",
    "materialize_connections_target",
    "materialize_connection_token",
    "materialize_connection_socket",
    "materialize_connection_token_create_request",
    "materialize_connection_socket_create_request",
    "materialize_data_list_request",
    "materialize_data_read_request",
    "materialize_data_write_request",
    "materialize_data_delete_request",
    "materialize_context_create_request",
    "materialize_instance_create_request",
    "materialize_context_delete_request",
    "materialize_instance_delete_request",
    "discover_contexts",
    "discover_instances",
    "discover_data",
    "discover_connections",
)
EXPECTED_OBJECTS = {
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
SUPPORT_MODULES = {
    "runtime_support",
    "runtime_support.shared",
    "runtime_support.connection",
    "runtime_support.daemon",
    "runtime_support.store",
    "runtime_support.data",
    "runtime_support.connections",
}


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


def test_roba_loom_declarative_contract_is_closed_and_self_consistent() -> None:
    composition = tomllib.loads((LOOM_ROOT / "composition.toml").read_text())
    assert tuple(composition["functions"]) == EXPECTED_FUNCTIONS

    loom = tomllib.loads((LOOM_ROOT / "loom.toml").read_text())
    assert loom["loom"] == {"id": "roba"}
    assert loom["entry"] == [{"target": "connection", "value": True}]
    assert set(loom["objects"]) == EXPECTED_OBJECTS

    dependencies = set(composition["compositions"])
    for object_id, specification in loom["objects"].items():
        assert isinstance(specification["description"], str)
        assert specification["description"]
        assert specification["strand"] in dependencies
        if "knot" in specification:
            assert specification["knot"] in dependencies
            assert isinstance(specification["field"], str)
            assert specification["field"]
        for offer in specification["offers"]:
            assert offer["target"] in EXPECTED_OBJECTS, object_id
            assert (offer.get("value") is True) ^ ("fields" in offer)
            if "fields" in offer:
                assert offer["fields"]
                assert len(offer["fields"]) == len(set(offer["fields"]))


def test_roba_loom_runtime_defines_every_exposed_method_explicitly() -> None:
    composition = tomllib.loads((LOOM_ROOT / "composition.toml").read_text())
    exposed = list(composition["functions"])
    current_functions = _runtime_functions((LOOM_ROOT / "runtime.py").read_bytes())

    assert tuple(exposed) == EXPECTED_FUNCTIONS
    for function_id in exposed:
        function = current_functions[function_id]
        assert function.args.args[0].arg == "self"
        assert function.args.vararg is None
        assert function.args.kwarg is None
        assert function.returns is not None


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
        for function_id in EXPECTED_FUNCTIONS:
            assert callable(instance.api.require(function_id))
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
