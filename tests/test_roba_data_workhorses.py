from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from roba import RobaClient, TransportError, create_context, start_daemon, stop_daemon

from dix.core import CompositionComponent, ModuleComponent, create_core_component_registry
from dix.core.composition import CompositionInstanceSpec
from dix.modules import first_party_module_path


def _apis(root: Path):
    registry = create_core_component_registry()
    modules = registry.require("module", ModuleComponent)
    compositions = registry.require("composition", CompositionComponent)
    for module_id in ("dix/state", "dix/cli", "dix/norn", "dix/roba"):
        modules.load_module(first_party_module_path(module_id), module_id=module_id)
    return {
        kind: compositions.create_instance(
            CompositionInstanceSpec(kind, f"dix/roba/{kind}", {}, root),
            owner_scope_id="data-workhorses",
        ).api
        for kind in ("context_access", "data")
    }


def _access(locator: str, token: str) -> dict[str, object]:
    return {"context_locator": locator, "token": token}


def test_authenticated_data_discovery_preserves_independent_capabilities(
    tmp_path: Path,
) -> None:
    runtime = TemporaryDirectory(prefix="dx189-data-")
    root = Path(runtime.name)
    environment = {
        "ROBA_RUNTIME_ROOT": str(root / "runtime"),
        "ROBA_LOGS_ROOT": str(root / "logs"),
    }
    daemon = start_daemon("data-discovery", timeout=5, env=environment)
    try:
        context = create_context(
            context_id="project",
            name="Project",
            control=str(daemon.control_locator),
            control_token=daemon.control_token,
            env=environment,
        )
        locator = str(context.direct_locator)
        owner = RobaClient(env={}, timeout=5).context(
            locator=locator, token=context.owner_token
        )
        owner.set("z-last", {"secret": "not-in-key-list"})
        owner.set("a-first", 1)
        owner.instance_create(
            instance_id="work",
            state={"nested": {"items": [1, 2]}, "alpha": True},
        )
        principals = {
            "context-reader": owner.token_create(
                token_id="context-reader", read=["context"]
            ),
            "context-writer": owner.token_create(
                token_id="context-writer", write=["context"]
            ),
            "instance-reader": owner.token_create(
                token_id="instance-reader", read=["instance:work"]
            ),
            "instance-writer": owner.token_create(
                token_id="instance-writer", write=["instance:work"]
            ),
            "instance-rw": owner.token_create(
                token_id="instance-rw",
                read=["instance:work"],
                write=["instance:work"],
            ),
        }
        apis = _apis(tmp_path)
        access_api = apis["context_access"]
        data = apis["data"]
        owner_access = _access(locator, context.owner_token)

        assert data.require("keys")(access=owner_access) == ["a-first", "z-last"]
        assert data.require("keys")(
            access=owner_access, instance_id="work"
        ) == ["alpha", "nested"]

        for principal_id, expected_access in (
            ("context-reader", {"context": ["read"]}),
            ("context-writer", {"context": ["write"]}),
            ("instance-reader", {"instance:work": ["read"]}),
            ("instance-writer", {"instance:work": ["write"]}),
            ("instance-rw", {"instance:work": ["read", "write"]}),
        ):
            inspected = access_api.require("inspect")(
                _access(locator, str(principals[principal_id]["token"]))
            )
            assert inspected["principal"]["access"] == expected_access

        context_reader = _access(locator, str(principals["context-reader"]["token"]))
        context_writer = _access(locator, str(principals["context-writer"]["token"]))
        instance_reader = _access(locator, str(principals["instance-reader"]["token"]))
        instance_writer = _access(locator, str(principals["instance-writer"]["token"]))
        instance_rw = _access(locator, str(principals["instance-rw"]["token"]))

        assert data.require("keys")(access=context_reader) == ["a-first", "z-last"]
        assert data.require("keys")(
            access=instance_reader, instance_id="work"
        ) == ["alpha", "nested"]
        assert data.require("keys")(access=instance_rw, instance_id="work") == [
            "alpha",
            "nested",
        ]

        for access, instance_id in (
            (context_writer, ""),
            (instance_writer, "work"),
        ):
            data.require("set")(
                access=access,
                instance_id=instance_id,
                key="written",
                value={"known": "only-to-writer"},
            )
            with pytest.raises(TransportError, match="403"):
                data.require("keys")(access=access, instance_id=instance_id)
            with pytest.raises(TransportError, match="403"):
                data.require("get")(
                    access=access, instance_id=instance_id, key="written"
                )
            assert data.require("delete")(
                access=access, instance_id=instance_id, key="written"
            ) == {"deleted": "written"}
    finally:
        stop_daemon(daemon="id:data-discovery", env=environment)
        runtime.cleanup()
