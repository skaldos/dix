from __future__ import annotations

import ast
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from roba import RobaClient, TransportError, create_context, start_daemon, stop_daemon

from dix.bootstrap import build_launcher
from dix.core import (
    ApplicationComponent,
    CompositionComponent,
    ModuleComponent,
    create_core_component_registry,
)
from dix.core.application import ApplicationInstanceSpec
from dix.core.composition import CompositionInstanceSpec
from dix.modules import first_party_module_path

ROOT = Path(__file__).resolve().parents[1]
LAUNCHER_SPEC = ROOT / "examples/launchers/dix_roba.toml"


def _apis(root: Path):
    registry = create_core_component_registry()
    modules = registry.require("module", ModuleComponent)
    compositions = registry.require("composition", CompositionComponent)
    applications = registry.require("application", ApplicationComponent)
    for module_id in ("dix/state", "dix/cli", "dix/norn", "dix/roba"):
        modules.load_module(first_party_module_path(module_id), module_id=module_id)
    direct = compositions.create_instance(
        CompositionInstanceSpec("instance", "dix/roba/instance", {}, root),
        owner_scope_id="instance-test",
    ).api
    operations = compositions.create_instance(
        CompositionInstanceSpec("operations", "dix/roba/instance_operations", {}, root),
        owner_scope_id="instance-test",
    ).api
    app = applications.create_instance(
        ApplicationInstanceSpec("instance", "dix/roba/instance", {}, root),
        owner_scope_id="instance-test",
    ).api
    return direct, operations, app


def _access(locator: str, token: str | None) -> dict[str, object]:
    return {"context_locator": locator, "token": token}


def _cli(launcher: Path, environment: dict[str, str], *args: str):
    return subprocess.run(
        [sys.executable, str(launcher), *args], cwd=ROOT,
        env={**os.environ, **environment, "PYTHONPATH": str(ROOT / "src")},
        text=True, capture_output=True, check=False,
    )


def _cli_success(launcher: Path, environment: dict[str, str], *args: str):
    result = _cli(launcher, environment, *args)
    assert result.returncode == 0, result.stderr
    return ast.literal_eval(result.stdout.strip())


def test_instance_composition_norn_and_native_rights(tmp_path: Path,
                                                     monkeypatch: pytest.MonkeyPatch) -> None:
    with TemporaryDirectory(prefix="dx166-") as raw:
        env = {"ROBA_RUNTIME_ROOT": raw + "/r", "ROBA_LOGS_ROOT": raw + "/l"}
        daemon = start_daemon("instances", env=env)
        try:
            created = create_context(
                context_id="one", control=str(daemon.control_locator),
                control_token=daemon.control_token, env=env,
            )
            second = create_context(
                context_id="two", control=str(daemon.control_locator),
                control_token=daemon.control_token, env=env,
            )
            locator, owner_token = str(created.direct_locator), created.owner_token
            owner = RobaClient(env={}, timeout=5).context(locator=locator, token=owner_token)
            direct, operations, app = _apis(tmp_path)
            owner_access = _access(locator, owner_token)

            # No inferred Context scope, implicit token, or hidden grant on create.
            first = direct.require("create")(
                context_access=owner_access, instance_id="work", state={"initial": 7},
            )
            assert first["id"] == "work" and first["name"] == "work"
            assert direct.require("snapshot")(
                context_access=owner_access, instance_id="work",
            )["state"] == {"initial": 7}
            assert app.require("create")(
                locator=locator, token=owner_token, instance_id="other",
                name="Other", state_json='{"flag":true}',
            )["name"] == "Other"
            assert app.require("snapshot")(
                locator=locator, token=owner_token, instance_id="other",
            )["state"] == {"flag": True}

            manager_token = owner.token_create(token_id="manager", manage=["context"])["token"]
            manager_access = _access(locator, str(manager_token))
            assert direct.require("create")(
                context_access=manager_access, instance_id="managed",
            )["id"] == "managed"
            assert direct.require("delete")(
                context_access=manager_access, instance_id="managed",
            )["deleted"] == "managed"
            with pytest.raises(TransportError, match="403"):
                direct.require("snapshot")(
                    context_access=manager_access, instance_id="work",
                )

            instance_manager = owner.token_create(
                token_id="instance-manager", manage=["instance:work"],
            )["token"]
            instance_manager_access = _access(locator, str(instance_manager))
            with pytest.raises(TransportError, match="403"):
                direct.require("create")(
                    context_access=instance_manager_access, instance_id="denied",
                )
            with pytest.raises(TransportError, match="403"):
                direct.require("snapshot")(
                    context_access=instance_manager_access, instance_id="work",
                )
            with pytest.raises(TransportError, match="403"):
                direct.require("delete")(
                    context_access=instance_manager_access, instance_id="other",
                )

            reader_token = owner.token_create(
                token_id="reader", read=["instance:work", "instance:other"],
            )["token"]
            reader_access = _access(locator, str(reader_token))
            assert direct.require("snapshot")(
                context_access=reader_access, instance_id="work",
            )["state"] == {"initial": 7}
            writer_token = owner.token_create(
                token_id="writer", write=["instance:work"],
            )["token"]
            with pytest.raises(TransportError, match="403"):
                direct.require("snapshot")(
                    context_access=_access(locator, str(writer_token)), instance_id="work",
                )
            with pytest.raises(TransportError, match="403"):
                direct.require("delete")(
                    context_access=reader_access, instance_id="work",
                )
            other_only = owner.token_create(
                token_id="other-only", read=["instance:other"],
            )["token"]
            with pytest.raises(TransportError, match="403"):
                direct.require("snapshot")(
                    context_access=_access(locator, str(other_only)), instance_id="work",
                )
            with pytest.raises(TransportError):
                direct.require("snapshot")(
                    context_access=_access(str(second.direct_locator), str(reader_token)),
                    instance_id="work",
                )

            socket = owner.socket_create(
                socket_id="reader-socket", read=["instance:work", "instance:other"],
            )
            socket_access = _access("unix:" + str(socket["socket"]), None)
            assert direct.require("snapshot")(
                context_access=socket_access, instance_id="work",
            )["state"] == {"initial": 7}
            with pytest.raises(TransportError):
                direct.require("snapshot")(
                    context_access=_access("unix:" + str(socket["socket"]), owner_token),
                    instance_id="work",
                )
            # Ambient ROBA_CTX_TOKEN/ROBA_SCOPE must not rescue a tokenless direct locator.
            monkeypatch.setenv("ROBA_CTX_TOKEN", owner_token)
            monkeypatch.setenv("ROBA_SCOPE", "id:work")
            with pytest.raises(TransportError):
                direct.require("snapshot")(
                    context_access=_access(locator, None), instance_id="work",
                )

            request = {
                "context_access": owner_access, "instance_id": "knot",
                "name": "Knot", "state": {"via": "norn"}, "timeout": 5.0,
            }
            assert operations.require("execute")({
                "ignored": {"unexpected": True}, "create": request,
            })["create"]["id"] == "knot"
            assert operations.require("handle_snapshot")({
                "context_access": owner_access, "instance_id": "knot", "timeout": 5.0,
            })["state"] == {"via": "norn"}
            assert operations.require("handle_delete")({
                "context_access": owner_access, "instance_id": "knot", "timeout": 5.0,
            })["deleted"] == "knot"
            with pytest.raises(Exception, match="strand input value is incompatible"):
                operations.require("handle_create")({"instance_id": "missing-access"})
            with pytest.raises(Exception, match="strand input value is incompatible"):
                operations.require("handle_create")({**request, "state": [1, 2]})
            for action in ("snapshot", "delete"):
                with pytest.raises(Exception, match="strand input value is incompatible"):
                    operations.require(f"handle_{action}")({"instance_id": "missing-access"})

            # Invalid initial state never reaches native Create.
            for malformed in ("[]", "null", "NaN", '{"x":NaN}', '{"x":1e999}', "{bad"):
                with pytest.raises(ValueError, match="state_json must be one valid JSON object"):
                    app.require("create")(
                        locator=locator, token=owner_token, instance_id="not-created",
                        state_json=malformed,
                    )
            with pytest.raises(ValueError, match="initial state must be a JSON object"):
                direct.require("create")(
                    context_access=owner_access, instance_id="not-created", state=[1, 2],
                )
            with pytest.raises(ValueError, match="initial state must be a JSON object"):
                direct.require("create")(
                    context_access=owner_access, instance_id="not-created",
                    state={"bad": float("inf")},
                )
            with pytest.raises(TransportError, match="instance not found: not-created"):
                direct.require("snapshot")(
                    context_access=owner_access, instance_id="not-created",
                )

            deleted = direct.require("delete")(
                context_access=instance_manager_access, instance_id="work",
            )
            assert deleted["deleted"] == "work"
            assert {tuple(sorted(item.items())) for item in deleted["revoked_from"]} >= {
                tuple(sorted({"type": "token", "id": "reader"}.items())),
                tuple(sorted({"type": "socket", "id": "reader-socket"}.items())),
            }
            assert owner.token_info(token_id="reader")["access"] == {
                "instance:other": ["read"],
            }
            assert owner.socket_info(socket_id="reader-socket")["access"] == {
                "instance:other": ["read"],
            }
            direct.require("create")(
                context_access=owner_access, instance_id="work", state={"fresh": True},
            )
            with pytest.raises(TransportError, match="403"):
                direct.require("snapshot")(
                    context_access=reader_access, instance_id="work",
                )
            with pytest.raises(TransportError, match="403"):
                direct.require("snapshot")(
                    context_access=socket_access, instance_id="work",
                )
            assert direct.require("snapshot")(
                context_access=reader_access, instance_id="other",
            )["state"] == {"flag": True}
            assert direct.require("snapshot")(
                context_access=socket_access, instance_id="other",
            )["state"] == {"flag": True}
            context_manager_socket = owner.socket_create(
                socket_id="context-manager-socket", manage=["context"],
            )
            context_manager_socket_access = _access(
                "unix:" + str(context_manager_socket["socket"]), None,
            )
            assert direct.require("create")(
                context_access=context_manager_socket_access, instance_id="socket-managed",
            )["id"] == "socket-managed"
            assert direct.require("delete")(
                context_access=context_manager_socket_access, instance_id="socket-managed",
            )["deleted"] == "socket-managed"
            instance_manager_socket = owner.socket_create(
                socket_id="instance-manager-socket", manage=["instance:work"],
            )
            instance_manager_socket_access = _access(
                "unix:" + str(instance_manager_socket["socket"]), None,
            )
            with pytest.raises(TransportError, match="403"):
                direct.require("create")(
                    context_access=instance_manager_socket_access, instance_id="not-managed",
                )
            assert direct.require("delete")(
                context_access=instance_manager_socket_access, instance_id="work",
            )["deleted"] == "work"
            assert app.require("delete")(
                locator=locator, token=owner_token, instance_id="other",
            )["deleted"] == "other"
        finally:
            stop_daemon(daemon="id:instances", env=env)


def test_instance_source_cli_group_and_json_boundary(tmp_path: Path) -> None:
    launcher = build_launcher(LAUNCHER_SPEC, tmp_path / "dix_roba.py")
    with TemporaryDirectory(prefix="dx166-cli-") as raw:
        env = {"DIX_ROBA_RUNTIME_ROOT": raw + "/r", "DIX_ROBA_LOGS_ROOT": raw + "/l"}
        _cli_success(launcher, env, "managed", "start")
        try:
            context = _cli_success(
                launcher, env, "context", "create", "--context_id", "sample",
            )
            locator, owner = str(context["context_locator"]), str(context["owner_token"])
            created = _cli_success(
                launcher, env, "instance", "create", "--locator", locator,
                "--token", owner, "--instance_id", "initial", "--name", "Initial",
                "--state_json", '{"items":[1,true,null]}',
            )
            assert created["id"] == "initial" and created["name"] == "Initial"
            assert _cli_success(
                launcher, env, "instance", "snapshot", "--locator", locator,
                "--token", owner, "--instance_id", "initial",
            )["state"] == {"items": [1, True, None]}
            assert _cli_success(
                launcher, env, "instance", "create", "--locator", locator,
                "--token", owner, "--instance_id", "empty",
            )["id"] == "empty"
            socket = _cli_success(
                launcher, env, "socket", "create", "--locator", locator,
                "--token", owner, "--socket_id", "manager", "--manage", "context",
            )
            socket_locator = "unix:" + str(socket["socket"])
            assert _cli_success(
                launcher, env, "instance", "create", "--locator", socket_locator,
                "--instance_id", "socket-created",
            )["id"] == "socket-created"
            assert _cli(
                launcher, env, "instance", "create", "--locator", socket_locator,
                "--token", owner, "--instance_id", "token-on-socket",
            ).returncode != 0
            assert _cli_success(
                launcher, env, "instance", "delete", "--locator", socket_locator,
                "--instance_id", "socket-created",
            )["deleted"] == "socket-created"
            for malformed in ("[]", "null", "NaN", '{"bad":NaN}', '{"big":1e999}', "{bad"):
                result = _cli(
                    launcher, env, "instance", "create", "--locator", locator,
                    "--token", owner, "--instance_id", "forbidden",
                    "--state_json", malformed,
                )
                assert result.returncode != 0 and "state_json must be one valid JSON object" in result.stderr
            assert _cli(launcher, env, "instance", "snapshot", "--locator", locator,
                        "--token", owner, "--instance_id", "forbidden").returncode != 0
            assert _cli_success(
                launcher, env, "instance", "delete", "--locator", locator,
                "--token", owner, "--instance_id", "initial",
            )["deleted"] == "initial"
        finally:
            _cli_success(launcher, env, "daemon", "stop")
