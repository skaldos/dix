from __future__ import annotations

import tempfile
from pathlib import Path
from types import SimpleNamespace

import pytest
from roba import RobaClient, start_daemon, stop_daemon

from dix.core import CompositionComponent, ModuleComponent, create_core_component_registry
from dix.core.composition import CompositionInstanceSpec
from dix.modules import first_party_module_path


@pytest.fixture
def real_manager():
    with tempfile.TemporaryDirectory(prefix="dm-") as temp:
        root = Path(temp)
        config = {
            "daemon_id": "m",
            "runtime_root": str(root / "r"),
            "logs_root": str(root / "l"),
            "timeout": 5.0,
        }
        env = {"ROBA_RUNTIME_ROOT": config["runtime_root"], "ROBA_LOGS_ROOT": config["logs_root"]}
        registry = create_core_component_registry()
        modules = registry.require("module", ModuleComponent)
        comp = registry.require("composition", CompositionComponent)
        for name in ("dix/state", "dix/cli", "dix/norn", "dix/roba"):
            modules.load_module(first_party_module_path(name), module_id=name)

        def make(name):
            return comp.create_instance(
                CompositionInstanceSpec(name, "dix/roba/" + name, {}, root), owner_scope_id="test"
            ).api

        control = make("control")
        manager = make("manager")
        access = make("context_access")
        control.require("set")(config)
        manager.require("set_config")(config)
        creation = start_daemon("m", env=env)
        try:
            bootstrap = control.require("bootstrap")(
                control_locator=str(creation.control_locator), control_token=creation.control_token
            )
            client = RobaClient(env={}, timeout=5)
            yield SimpleNamespace(
                manager=manager,
                control=control,
                access=access,
                client=client,
                registry=registry,
                compositions=comp,
                config=config,
                root=root,
                bootstrap=bootstrap,
                controller=client.control(
                    locator=f"unix:{creation.control_socket}", token=creation.control_token
                ),
            )
        finally:
            stop_daemon(daemon="id:m", env=env)
            for name in ("context_access", "manager", "control"):
                comp.destroy_instance("test", name)
            for name in ("dix/roba", "dix/norn", "dix/cli", "dix/state"):
                modules.unload_module(name)
