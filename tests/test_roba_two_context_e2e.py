from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from roba import RobaClient, TransportError, create_context, stop_daemon

from dix.core import ApplicationComponent, ModuleComponent, create_core_component_registry
from dix.core.application import ApplicationInstanceSpec
from dix.modules import first_party_module_path


def _apps(root: Path):
    registry = create_core_component_registry()
    modules = registry.require("module", ModuleComponent)
    applications = registry.require("application", ApplicationComponent)
    for module_id in ("dix/state", "dix/cli", "dix/norn", "dix/roba"):
        modules.load_module(first_party_module_path(module_id), module_id=module_id)
    return {
        name: applications.create_instance(
            ApplicationInstanceSpec(name, f"dix/roba/{name}", {}, root),
            owner_scope_id="two-context",
        ).api
        for name in ("managed", "context", "data", "token", "socket")
    }


def test_two_contexts_are_independent_and_deleted_capabilities_do_not_rebind(
    tmp_path: Path,
) -> None:
    with TemporaryDirectory(prefix="dx165-") as raw:
        config = {
            "daemon_id": "two",
            "runtime_root": raw + "/runtime",
            "logs_root": raw + "/logs",
            "timeout": 5.0,
        }
        environment = {
            "ROBA_RUNTIME_ROOT": str(config["runtime_root"]),
            "ROBA_LOGS_ROOT": str(config["logs_root"]),
        }
        apps = _apps(tmp_path)
        managed = apps["managed"].require("start")(**config)
        try:
            alpha = apps["context"].require("create")(context_id="alpha", **config)
            beta = apps["context"].require("create")(context_id="beta", **config)
            alpha_locator, alpha_owner = str(alpha["context_locator"]), str(alpha["owner_token"])
            beta_locator, beta_owner = str(beta["context_locator"]), str(beta["owner_token"])
            assert alpha_owner != beta_owner
            assert alpha_locator != beta_locator

            alpha_writer = apps["token"].require("create")(
                locator=alpha_locator, token=alpha_owner, token_id="writer",
                write=["context"],
            )
            alpha_reader = apps["token"].require("create")(
                locator=alpha_locator, token=alpha_owner, token_id="reader",
                read=["context"],
            )
            beta_inbox = apps["socket"].require("create")(
                locator=beta_locator, token=beta_owner, socket_id="inbox",
                write=["context"],
            )
            beta_reader = apps["token"].require("create")(
                locator=beta_locator, token=beta_owner, token_id="reader",
                read=["context"],
            )
            apps["data"].require("set")(
                locator=alpha_locator, token=str(alpha_writer["token"]),
                key="alpha-only", value_json='"a"',
            )
            apps["data"].require("set")(
                locator=f"unix:{beta_inbox['socket']}", key="beta-only", value_json='"b"',
            )
            assert json.loads(apps["data"].require("get")(
                locator=alpha_locator, token=str(alpha_reader["token"]), key="alpha-only",
            )) == "a"
            assert json.loads(apps["data"].require("get")(
                locator=beta_locator, token=str(beta_reader["token"]), key="beta-only",
            )) == "b"
            with pytest.raises(TransportError):
                apps["data"].require("get")(
                    locator=alpha_locator, token=str(beta_reader["token"]), key="alpha-only",
                )
            with pytest.raises(TransportError):
                apps["data"].require("set")(
                    locator=beta_locator, token=str(alpha_writer["token"]),
                    key="cross-write", value_json="1",
                )

            alpha_client = RobaClient(env={}, timeout=5).context(
                locator=alpha_locator, token=alpha_owner,
            )
            alpha_client.instance_create(instance_id="work")
            instance_writer = apps["token"].require("create")(
                locator=alpha_locator, token=alpha_owner, token_id="instance-writer",
                write=["instance:work"],
            )
            apps["data"].require("set")(
                locator=alpha_locator, token=str(instance_writer["token"]),
                instance_id="work", key="first", value_json="1",
            )
            alpha_client.instance_delete(instance_id="work")
            alpha_client.instance_create(instance_id="work")
            with pytest.raises(TransportError, match="403"):
                apps["data"].require("set")(
                    locator=alpha_locator, token=str(instance_writer["token"]),
                    instance_id="work", key="stale", value_json="2",
                )
            apps["token"].require("access")(
                locator=alpha_locator, token=alpha_owner,
                token_id="instance-writer", write=["instance:work"],
            )
            apps["data"].require("set")(
                locator=alpha_locator, token=str(instance_writer["token"]),
                instance_id="work", key="explicit", value_json="3",
            )

            control = RobaClient(env=environment, timeout=5).control(
                locator=str(managed["control_locator"]),
                token=str(managed["control_token"]),
            )
            control.context_delete(context_id="alpha")
            recreated = create_context(
                context_id="alpha", control=str(managed["control_locator"]),
                control_token=str(managed["control_token"]), env=environment,
            )
            with pytest.raises(TransportError):
                apps["data"].require("set")(
                    locator=str(recreated.direct_locator), token=str(alpha_writer["token"]),
                    key="invalid-old-token", value_json="1",
                )
            # The old DIX registry is not silently reconstructed or replaced.
            stale = apps["context"].require("credentials")(
                context_id="alpha", **config,
            )
            assert stale["owner_token"] == alpha_owner
            with pytest.raises(TransportError):
                apps["data"].require("set")(
                    locator=str(recreated.direct_locator), token=str(stale["owner_token"]),
                    key="invalid-old-owner", value_json="1",
                )
            apps["data"].require("set")(
                locator=str(recreated.direct_locator), token=recreated.owner_token,
                key="new-owner", value_json="true",
            )
            assert json.loads(apps["data"].require("get")(
                locator=beta_locator, token=str(beta_reader["token"]), key="beta-only",
            )) == "b"
        finally:
            stop_daemon(daemon="id:two", env=environment)
