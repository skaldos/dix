from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from roba import (
    ResourceNotFound,
    RobaClient,
    TransportError,
    principal_socket,
    start_daemon,
    stop_daemon,
)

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
            owner_scope_id="store-workhorses",
        ).api
        for kind in ("context", "instance")
    }


def _access(locator: str, token: str | None) -> dict[str, object]:
    return {"context_locator": locator, "token": token}


def test_native_store_workhorses_are_explicit_and_registry_free(tmp_path: Path) -> None:
    runtime = TemporaryDirectory(prefix="dx185-")
    root = Path(runtime.name)
    environment = {
        "ROBA_RUNTIME_ROOT": str(root / "runtime"),
        "ROBA_LOGS_ROOT": str(root / "logs"),
    }
    daemon = start_daemon("native-store", timeout=5, env=environment)
    apis = _apis(tmp_path)
    contexts = apis["context"]
    instances = apis["instance"]
    control_locator = str(daemon.control_locator)
    try:
        assert contexts.require("native_list")(
            control_locator=control_locator,
            control_token=daemon.control_token,
            environment=environment,
        ) == []
        created_b = contexts.require("native_create")(
            control_locator=control_locator,
            control_token=daemon.control_token,
            context_id="b-context",
            name="B",
            environment=environment,
        )
        created_a = contexts.require("native_create")(
            control_locator=control_locator,
            control_token=daemon.control_token,
            context_id="a-context",
            name="A",
            environment=environment,
        )
        assert created_a["context_id"] == "a-context"
        assert created_a["owner_token"]
        assert created_b["context_id"] == "b-context"
        assert [item["id"] for item in contexts.require("native_list")(
            control_locator=control_locator,
            control_token=daemon.control_token,
            environment=environment,
        )] == ["a-context", "b-context"]

        # Native creation neither requires nor creates the DIX registry Context/socket.
        assert not (root / "runtime" / "daemons" / "native-store" / "contexts" / "dix.control").exists()
        assert not principal_socket(
            "native-store", "dix.control", "a-context", environment,
        ).exists()

        with pytest.raises(TransportError, match="409"):
            contexts.require("native_create")(
                control_locator=control_locator,
                control_token=daemon.control_token,
                context_id="a-context",
                environment=environment,
            )
        with pytest.raises(TransportError, match="401"):
            contexts.require("native_list")(
                control_locator=control_locator,
                control_token="wrong-control-token",
                environment=environment,
            )

        direct_locator = f"unix:{created_a['socket']}"
        owner_token = str(created_a["owner_token"])
        owner_access = _access(direct_locator, owner_token)
        assert instances.require("list")(
            context_access=owner_access,
        ) == []
        instances.require("create")(
            context_access=owner_access,
            instance_id="z-instance",
            state={"position": 2},
        )
        instances.require("create")(
            context_access=owner_access,
            instance_id="a-instance",
            state={"position": 1},
        )
        assert [item["id"] for item in instances.require("list")(
            context_access=owner_access,
        )] == ["a-instance", "z-instance"]

        owner = RobaClient(env={}, timeout=5).context(
            locator=direct_locator,
            token=owner_token,
        )
        no_read = owner.token_create(
            token_id="no-read",
            manage=["context"],
        )
        with pytest.raises(TransportError, match="403"):
            instances.require("list")(
                context_access=_access(direct_locator, str(no_read["token"])),
            )
        with pytest.raises(ResourceNotFound, match="instance not found"):
            instances.require("delete")(
                context_access=owner_access,
                instance_id="missing",
            )
        assert instances.require("delete")(
            context_access=owner_access,
            instance_id="a-instance",
        )["deleted"] == "a-instance"

        assert contexts.require("native_delete")(
            control_locator=control_locator,
            control_token=daemon.control_token,
            context_id="a-context",
            environment=environment,
        ) == {"deleted": "a-context"}
        with pytest.raises(ResourceNotFound, match="context not found"):
            contexts.require("native_delete")(
                control_locator=control_locator,
                control_token=daemon.control_token,
                context_id="a-context",
                environment=environment,
            )
    finally:
        stop_daemon(daemon="id:native-store", env=environment)
        runtime.cleanup()
