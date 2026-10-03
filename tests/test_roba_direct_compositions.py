from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from roba import ContextApi, RobaClient, TransportError, create_context, start_daemon, stop_daemon

from dix.core import CompositionComponent, ModuleComponent, create_core_component_registry
from dix.core.composition import CompositionInstanceSpec
from dix.modules import first_party_module_path


def _apis(root: Path):
    registry = create_core_component_registry()
    modules = registry.require("module", ModuleComponent)
    compositions = registry.require("composition", CompositionComponent)
    for module_id in ("dix/state", "dix/cli", "dix/norn", "dix/roba"):
        modules.load_module(first_party_module_path(module_id), module_id=module_id)
    result = {}
    for kind in (
        "data", "token", "socket", "token_operations", "socket_operations", "context",
    ):
        result[kind] = compositions.create_instance(
            CompositionInstanceSpec(kind, f"dix/roba/{kind}", {}, root),
            owner_scope_id="test",
        ).api
    result["data_operations"] = result["data"]
    result["context_operations"] = result["context"]
    return result


def _access(locator: str, token: str | None) -> dict[str, object]:
    return {"context_locator": locator, "token": token}


def _modeled_state_api(root: Path, access: dict[str, object]):
    (root / "model.toml").write_text('name = "State"\n[fields.value]\ntype = "string"\n')
    registry = create_core_component_registry()
    modules = registry.require("module", ModuleComponent)
    compositions = registry.require("composition", CompositionComponent)
    for module_id in ("dix/state", "dix/cli", "dix/norn", "dix/roba"):
        modules.load_module(first_party_module_path(module_id), module_id=module_id)
    return compositions.create_instance(
        CompositionInstanceSpec(
            "modeled", "dix/roba/state", {"model": "model.toml", "access": access}, root,
        ),
        owner_scope_id="test",
    ).api


def test_direct_norn_handlers_validate_before_any_remote_operation(tmp_path: Path) -> None:
    apis = _apis(tmp_path)
    for kind, actions in (
        ("data", ("get", "set", "delete")),
        ("token", ("create", "list", "info", "access", "delete")),
        ("socket", ("create", "list", "info", "access", "delete")),
        ("context", ("create", "list", "credentials")),
    ):
        for action in actions:
            with pytest.raises(Exception, match="strand input value is incompatible"):
                operations = (
                    apis[kind]
                    if kind in {"data", "context"}
                    else apis[f"{kind}_operations"]
                )
                operations.require(f"handle_{action}")({"timeout": 5.0})


def test_direct_data_and_principals_keep_read_write_independent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime = TemporaryDirectory(prefix="dx163-")
    root = Path(runtime.name)
    environment = {
        "ROBA_RUNTIME_ROOT": str(root / "runtime"),
        "ROBA_LOGS_ROOT": str(root / "logs"),
    }
    creation = start_daemon("direct-test", timeout=5, env=environment)
    try:
        context = create_context(
            context_id="data", control=str(creation.control_locator),
            control_token=creation.control_token, env=environment,
        )
        locator = str(context.direct_locator)
        owner_access = _access(locator, context.owner_token)
        owner = RobaClient(env={}, timeout=5).context(
            locator=locator, token=context.owner_token,
        )
        owner.instance_create(instance_id="work")
        apis = _apis(tmp_path)
        data, tokens, sockets = (apis[kind] for kind in ("data", "token", "socket"))

        # No DIX Control access is configured; every operation uses only this Context access.
        writer = tokens.require("create")(
            context_access=owner_access, token_id="writer", write=["context", "instance:work"],
        )
        reader = tokens.require("create")(
            context_access=owner_access, token_id="reader", read=["context", "instance:work"],
        )
        writer_access = _access(locator, str(writer["token"]))
        reader_access = _access(locator, str(reader["token"]))
        operation_request = {
            "access": writer_access,
            "key": "through-norn",
            "value": "yes",
            "instance_id": "",
            "timeout": 5.0,
        }
        operations = apis["data"]
        assert operations.require("execute")({
            "ignored": {"anything": True}, "set": operation_request,
        })["set"]["key"] == "through-norn"
        with pytest.raises(Exception, match="strand input value is incompatible"):
            operations.require("handle_set")({"key": "missing-access"})
        with monkeypatch.context() as patch:
            def reject_read(*_args: object, **_kwargs: object) -> None:
                raise AssertionError("unexpected read before write")

            patch.setattr(ContextApi, "get", reject_read)
            patch.setattr(ContextApi, "state", reject_read)
            assert data.require("set")(
                access=writer_access, key="new", value={"a": 1},
            )["key"] == "new"
        assert data.require("set")(access=writer_access, key="new", value=2)["key"] == "new"
        assert data.require("delete")(access=writer_access, key="new")["deleted"] == "new"
        assert data.require("set")(
            access=writer_access, key="work", value=True, instance_id="work",
        )["key"] == "work"
        assert data.require("get")(
            access=reader_access, key="work", instance_id="work",
        ) is True
        with pytest.raises(TransportError, match="403"):
            data.require("get")(access=writer_access, key="work", instance_id="work")
        with pytest.raises(TransportError, match="403"):
            data.require("set")(access=reader_access, key="work", value=False, instance_id="work")

        # Public metadata cannot reconstruct a secret, and access replacement is not a merge.
        assert "token" not in tokens.require("info")(
            context_access=owner_access, token_id="writer",
        )
        assert all("token" not in record for record in tokens.require("list")(
            context_access=owner_access,
        ))
        grantor = tokens.require("create")(
            context_access=owner_access, token_id="grantor", grant=["context"],
        )
        delegated = tokens.require("create")(
            context_access=_access(locator, str(grantor["token"])),
            token_id="delegated", write=["context"],
        )
        assert data.require("set")(
            access=_access(locator, str(delegated["token"])), key="delegated", value=7,
        )["key"] == "delegated"
        changed = tokens.require("access")(
            context_access=owner_access, token_id="writer", read=["context"],
        )
        assert changed["access"] == {"context": ["read"]}
        with pytest.raises(TransportError, match="403"):
            data.require("set")(access=writer_access, key="new", value="denied")

        inbox = sockets.require("create")(
            context_access=owner_access, socket_id="inbox", write=["context"],
        )
        inbox_access = _access(f"unix:{inbox['socket']}", None)
        assert data.require("set")(access=inbox_access, key="socket-only", value="ok")["key"] == "socket-only"
        assert data.require("get")(access=reader_access, key="socket-only") == "ok"
        with pytest.raises(TransportError, match="403"):
            data.require("get")(access=inbox_access, key="socket-only")
        with pytest.raises(TransportError, match="token is invalid on a capability socket"):
            data.require("set")(
                access=_access(f"unix:{inbox['socket']}", context.owner_token),
                key="forbidden-header", value=True,
            )
        with pytest.raises(TransportError, match="403"):
            _modeled_state_api(tmp_path, inbox_access).require("set")({"value": "no-read"})
        assert "token" not in sockets.require("info")(
            context_access=owner_access, socket_id="inbox",
        )
        assert any(record["id"] == "inbox" for record in sockets.require("list")(
            context_access=owner_access,
        ))
        sockets.require("access")(
            context_access=owner_access, socket_id="inbox", read=["context"],
        )
        with pytest.raises(TransportError, match="403"):
            data.require("set")(access=inbox_access, key="new", value=3)
        assert data.require("get")(access=inbox_access, key="socket-only") == "ok"
        assert sockets.require("delete")(
            context_access=owner_access, socket_id="inbox",
        )["deleted"] == "inbox"
        assert tokens.require("delete")(
            context_access=owner_access, token_id="delegated",
        )["deleted"] == "delegated"
    finally:
        stop_daemon(daemon="id:direct-test", env=environment)
        runtime.cleanup()
