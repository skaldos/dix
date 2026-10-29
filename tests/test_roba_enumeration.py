"""Direct Composition and unchanged Loom enumeration must never use snapshots."""

from __future__ import annotations

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx
import pytest
from roba import (
    ContextApi,
    ResourceNotFound,
    RobaClient,
    TransportError,
    create_context,
    start_daemon,
    stop_daemon,
)

from dix.core import (
    CompositionComponent,
    ModuleComponent,
    create_core_component_registry,
)
from dix.core.composition import CompositionInstanceSpec
from dix.modules import first_party_module_path


def graph(root):
    registry = create_core_component_registry()
    modules = registry.require("module", ModuleComponent)
    compositions = registry.require("composition", CompositionComponent)
    loaded, instances = [], []
    for module in ("dix/state", "dix/cli", "dix/norn", "dix/roba"):
        modules.load_module(first_party_module_path(module), module_id=module)
        loaded.append(module)

    def create(kind):
        instance = compositions.create_instance(
            CompositionInstanceSpec(kind, f"dix/roba/{kind}", {}, root),
            owner_scope_id="enum",
        )
        instances.append(kind)
        return instance

    def close():
        for ident in reversed(instances):
            compositions.destroy_instance("enum", ident)
        for module in reversed(loaded):
            modules.unload_module(module)

    return create, close


def test_direct_and_loom_enumeration_uses_only_native_names_and_metadata(tmp_path):
    create, close = graph(tmp_path)
    with TemporaryDirectory(prefix="d-enum-") as raw:
        env = {"ROBA_RUNTIME_ROOT": raw + "/r", "ROBA_LOGS_ROOT": raw + "/l"}
        daemon = None
        try:
            daemon = start_daemon("proof", env=env)
            target = create_context(
                context_id="main",
                control=str(daemon.control_locator),
                control_token=daemon.control_token,
                env=env,
            )
            owner = RobaClient(env={}).context(
                locator=str(target.direct_locator), token=target.owner_token
            )
            owner.set("keys", "context-sentinel-dx244")
            owner.set("nested", {"x": [True, None]})
            owner.instance_create(
                instance_id="alpha", state={"value": "instance-sentinel-dx244"}
            )
            owner.instance_create(instance_id="zeta")
            ro = owner.token_create(token_id="reader", read=["context"])
            wo = owner.token_create(token_id="writer", write=["instance:alpha"])
            scoped = owner.token_create(token_id="scoped", read=["instance:alpha"])
            socket = owner.socket_create(
                socket_id="reader", read=["context", "instance:alpha"]
            )
            access = {
                "context_locator": str(target.direct_locator),
                "token": target.owner_token,
            }
            data = create("data").api
            instances = create("instance").api
            execute = create("loom").api.require("execute")
            connection = {"context_id": "main", **access, "timeout": 5.0}
            requests = []
            original = httpx.Client.request

            def observed(client, method, url, *args, **kwargs):
                response = original(client, method, url, *args, **kwargs)
                path = str(url)
                requests.append(
                    {"method": method, "path": path, "status": response.status_code}
                )
                if (
                    path.endswith(("/state-keys", "/instances"))
                    and response.status_code == 200
                ):
                    assert "sentinel-dx244" not in response.text
                    result = response.json()
                    if path.endswith("/state-keys"):
                        assert set(result) == {"keys"}
                    else:
                        assert set(result) == {"instances"}
                        assert all(
                            set(x) == {"id", "name", "created_at", "updated_at"}
                            for x in result["instances"]
                        )
                return response

            def forbidden(*args, **kwargs):
                raise AssertionError("Snapshot/State/Get during enumeration")

            def ref(items, ident):
                found = [item for item in items if item["object_id"] == ident]
                assert len(found) == 1
                assert set(found[0]) == {"object_id", "description", "value"}
                return found[0]["value"]

            def offers(conn, kind):
                chosen = ref(execute(conn, "connection"), kind)
                connected = ref(execute(chosen, kind), "connect")
                return execute(connected, "connect")

            before = json.dumps(owner.snapshot(), sort_keys=True)
            with (
                patch.object(ContextApi, "state", forbidden),
                patch.object(ContextApi, "snapshot", forbidden),
                patch.object(ContextApi, "instance_snapshot", forbidden),
                patch.object(ContextApi, "get", forbidden),
                patch.object(httpx.Client, "request", observed),
            ):
                assert data.require("keys")(access=access) == ["keys", "nested"]
                assert (
                    len(requests) == 1 and requests[-1]["path"] == "/context/state-keys"
                )
                assert data.require("keys")(access=access, instance_id="alpha") == [
                    "value"
                ]
                assert len(requests) == 2
                metadata = instances.require("list")(context_access=access)
                assert [x["id"] for x in metadata] == ["alpha", "zeta"]
                assert (
                    len(requests) == 3 and requests[-1]["path"] == "/context/instances"
                )
                assert all(
                    set(x) == {"id", "name", "created_at", "updated_at"}
                    for x in metadata
                )
                assert (
                    instances.require("list")(
                        context_access={**access, "token": ro["token"]}
                    )
                    == []
                )
                assert data.require("keys")(
                    access={**access, "token": scoped["token"]}, instance_id="alpha"
                ) == ["value"]
                for operation in (
                    lambda: instances.require("list")(
                        context_access={**access, "token": scoped["token"]}
                    ),
                    lambda: data.require("keys")(
                        access={**access, "token": wo["token"]}, instance_id="alpha"
                    ),
                    lambda: data.require("keys")(access={**access, "token": "invalid"}),
                ):
                    with pytest.raises(TransportError):
                        operation()
                socket_access = {
                    "context_locator": "unix:" + socket["socket"],
                    "token": None,
                }
                assert data.require("keys")(
                    access=socket_access, instance_id="alpha"
                ) == ["value"]
                assert [
                    x["id"]
                    for x in instances.require("list")(context_access=socket_access)
                ] == ["alpha"]
                store = offers(connection, "store")
                assert [x["object_id"] for x in store] == [
                    "connection",
                    "connection",
                    "create",
                ]
                assert [x["value"]["instance_id"] for x in store[:2]] == [
                    "alpha",
                    "zeta",
                ]
                available = offers(connection, "data")
                assert [x["object_id"] for x in available] == [
                    "connection",
                    "connection",
                    "list",
                    "read",
                    "write",
                    "delete",
                ]
                assert ref(execute(ref(available, "list"), "list"), "keys") == [
                    "keys",
                    "nested",
                ]
                child = offers({**connection, "instance_id": "alpha"}, "data")
                assert ref(execute(ref(child, "list"), "list"), "keys") == ["value"]
                # Instance-only discovery uses principal.access, not a privileged topology fallback.
                restricted = offers({**connection, "token": scoped["token"]}, "data")
                assert [x["object_id"] for x in restricted] == ["connection"]
                assert restricted[0]["value"]["instance_id"] == "alpha"
            assert json.dumps(owner.snapshot(), sort_keys=True) == before
            assert not any(
                "/snapshot" in x["path"] or "/state/" in x["path"] for x in requests
            )
            enumeration_count = len(requests)
            with patch.object(httpx.Client, "request", observed):
                assert (
                    ref(
                        execute({**ref(available, "read"), "key": "keys"}, "read"),
                        "value",
                    )
                    == "context-sentinel-dx244"
                )
            assert len(requests) == enumeration_count + 1
            assert requests[-1]["path"] == "/context/state/keys"
            evidence = os.environ.get("DIX_ENUMERATION_EVIDENCE_DIR")
            if evidence:
                out = Path(evidence)
                out.mkdir(parents=True, exist_ok=True)
                (out / "dix-proof.json").write_text(
                    json.dumps(
                        {
                            "requests": requests,
                            "enumeration_calls": enumeration_count,
                            "target_unchanged": True,
                            "explicit_get_calls": 1,
                            "snapshot_calls": 0,
                            "loom_contract_unchanged": True,
                        },
                        indent=2,
                    )
                    + "\n"
                )
        finally:
            try:
                if daemon is not None:
                    stop_daemon(daemon="id:proof", env=env)
            finally:
                close()


def test_direct_errors_and_old_server_never_trigger_snapshot_fallback(
    tmp_path, monkeypatch
):
    create, close = graph(tmp_path)
    try:
        data, instances = create("data"), create("instance")
        calls = []

        class OldServer:
            def keys(self):
                calls.append("keys")
                raise ResourceNotFound("new route unavailable")

            def instances(self):
                calls.append("instances")
                raise ResourceNotFound("new route unavailable")

            def state(self):
                raise AssertionError("state fallback")

            def snapshot(self):
                raise AssertionError("snapshot fallback")

            def get(self, *args):
                raise AssertionError("read fallback")

        for bound, method in ((data, "keys"), (instances, "list")):
            monkeypatch.setattr(bound.runtime, "_client", lambda *args: OldServer())
            with pytest.raises(ResourceNotFound):
                bound.api.require(method)(
                    **({"access": {}} if method == "keys" else {"context_access": {}})
                )
        assert calls == ["keys", "instances"]

        class Malformed:
            def instances(self):
                return [{"id": "x", "state": {}}]

        monkeypatch.setattr(instances.runtime, "_client", lambda *args: Malformed())
        with pytest.raises(TypeError):
            instances.api.require("list")(context_access={})
    finally:
        close()
