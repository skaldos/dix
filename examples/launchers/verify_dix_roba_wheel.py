from __future__ import annotations

import os
import subprocess
import sys
import textwrap
from pathlib import Path

EXPECTED_ROBA_COMMIT = "0d3c8d0a7182829d9ebdab3d452caac0489614c4"
REPOSITORY = Path(__file__).resolve().parents[2]
ROBA_REPOSITORY = Path(os.environ.get("DIX_ROBA_SOURCE", REPOSITORY.parent / "roba")).resolve()


def _run(*command: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, cwd=cwd, text=True, capture_output=True, check=False)


def _require(completed: subprocess.CompletedProcess[str]) -> None:
    if completed.returncode:
        raise RuntimeError(
            f"command failed ({completed.returncode}): {' '.join(completed.args)}\n"
            f"stdout:\n{completed.stdout}\nstderr:\n{completed.stderr}"
        )


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("usage: verify_dix_roba_wheel.py OUTPUT_DIR")
    output = Path(sys.argv[1]).resolve()
    if output.exists():
        raise SystemExit(f"output path already exists: {output}")
    output.mkdir(parents=True)

    git_root = _run("git", "rev-parse", "--show-toplevel", cwd=ROBA_REPOSITORY)
    if git_root.returncode == 0 and Path(git_root.stdout.strip()).resolve() == ROBA_REPOSITORY:
        roba_head = _run("git", "rev-parse", "HEAD", cwd=ROBA_REPOSITORY).stdout.strip()
    else:
        roba_head = os.environ.get("DIX_ROBA_ARCHIVE_COMMIT", "")
    if roba_head != EXPECTED_ROBA_COMMIT:
        raise RuntimeError(f"unexpected ROBA commit: {roba_head}")

    roba_wheels = output / "roba-wheel"
    dix_wheels = output / "dix-wheel"
    roba_wheels.mkdir()
    dix_wheels.mkdir()
    _require(_run("uv", "build", "--wheel", "--out-dir", str(roba_wheels), cwd=ROBA_REPOSITORY))
    _require(_run("uv", "build", "--wheel", "--no-sources", "--out-dir", str(dix_wheels), cwd=REPOSITORY))
    roba_wheel = next(roba_wheels.glob("roba-*.whl"))
    dix_wheel = next(dix_wheels.glob("dix-*.whl"))

    environment = output / "venv"
    _require(_run("uv", "venv", "--python", "3.12", str(environment), cwd=output))
    python = environment / "bin" / "python"
    requirements = output / "requirements.txt"
    requirements.write_text(
        f"roba @ {roba_wheel.as_uri()}\ndix[roba] @ {dix_wheel.as_uri()}\n"
    )
    _require(_run("uv", "pip", "install", "--python", str(python), "-r", str(requirements), cwd=output))

    script = output / "wheel_execution.py"
    script.write_text(
        textwrap.dedent(
            '''\
            import json
            from pathlib import Path
            from tempfile import TemporaryDirectory

            import roba
            from dix.core import (
                ApplicationComponent,
                CompositionComponent,
                ModuleComponent,
                create_core_component_registry,
            )
            from dix.core.application import ApplicationInstanceSpec
            from dix.core.composition import CompositionInstanceSpec
            from dix.modules import first_party_module_path

            registry = create_core_component_registry()
            modules = registry.require("module", ModuleComponent)
            applications = registry.require("application", ApplicationComponent)
            compositions = registry.require("composition", CompositionComponent)
            for module_id in ("dix/state", "dix/cli", "dix/norn", "dix/roba"):
                modules.load_module(first_party_module_path(module_id), module_id=module_id)
            with TemporaryDirectory(prefix="dix-roba-wheel-") as raw:
                root = Path(raw)
                cli = applications.create_instance(
                    ApplicationInstanceSpec("cli", "dix/roba/cli", {}, root),
                    owner_scope_id="wheel-cli",
                )
                assert [item.id for item in cli.api.functions()] == ["main"]
                config = {
                    "daemon_id": "wheel",
                    "runtime_root": str(root / "runtime"),
                    "logs_root": str(root / "logs"),
                    "timeout": 5.0,
                }
                connection_config = {**config, "daemon_id": "wheel-connect"}
                connection_loom = compositions.create_instance(
                    CompositionInstanceSpec(
                        "roba_loom", "dix/roba/loom", {}, root,
                    ),
                    owner_scope_id="wheel-connect",
                )
                connection_execute = connection_loom.api.require("execute")

                def select(references, object_id):
                    matches = [
                        item for item in references
                        if item["object_id"] == object_id
                    ]
                    assert len(matches) == 1
                    return matches[0]

                def connection_inventory(connection):
                    targets = connection_execute(connection, "connection")
                    connections = select(targets, "connections")
                    connect = select(
                        connection_execute(
                            connections["value"], connections["object_id"]
                        ),
                        "connect",
                    )
                    return connection_execute(
                        connect["value"], connect["object_id"]
                    )

                def create_connection(connection, object_id, connection_id, **rights):
                    form = select(connection_inventory(connection), object_id)
                    request = dict(form["value"])
                    request.update(
                        connection_id=connection_id,
                        name=connection_id.upper(),
                        **rights,
                    )
                    return select(
                        connection_execute(request, object_id), "connection"
                    )

                connection_ref = connection_execute(connection_config)[0]
                assert connection_ref["object_id"] == "connection"
                daemon_ref = connection_execute(
                    connection_ref["value"], connection_ref["object_id"]
                )[0]
                connect_ref = connection_execute(
                    daemon_ref["value"], daemon_ref["object_id"]
                )[0]
                start_ref = connection_execute(
                    connect_ref["value"], connect_ref["object_id"]
                )[0]
                connection_ref = connection_execute(
                    start_ref["value"], start_ref["object_id"]
                )[0]
                assert isinstance(connection_ref["value"]["control_token"], str)
                targets = connection_execute(
                    connection_ref["value"], connection_ref["object_id"]
                )
                assert [item["object_id"] for item in targets] == [
                    "daemon", "store", "data"
                ]
                store_ref = next(
                    item for item in targets if item["object_id"] == "store"
                )
                store_connect = connection_execute(
                    store_ref["value"], store_ref["object_id"]
                )[0]
                context_refs = connection_execute(
                    store_connect["value"], store_connect["object_id"]
                )
                assert [item["object_id"] for item in context_refs] == ["create"]
                context_request = dict(context_refs[0]["value"])
                context_request.update(context_id="store", name="Store")
                context_connection = connection_execute(context_request, "create")[0]
                assert set(context_connection["value"]) == {
                    "context_id", "context_locator", "token", "timeout",
                }
                capability_data = next(
                    item for item in targets if item["object_id"] == "data"
                )
                capability_data_connect = connection_execute(
                    capability_data["value"], capability_data["object_id"]
                )[0]
                data_contexts = connection_execute(
                    capability_data_connect["value"],
                    capability_data_connect["object_id"],
                )
                store_contexts = connection_execute(
                    store_connect["value"], store_connect["object_id"]
                )
                assert [item["value"] for item in data_contexts] == [
                    item["value"] for item in store_contexts
                    if item["object_id"] == "connection"
                ]
                context_store = next(
                    item for item in connection_execute(
                        context_connection["value"], context_connection["object_id"]
                    ) if item["object_id"] == "store"
                )
                context_connect = connection_execute(
                    context_store["value"], context_store["object_id"]
                )[0]
                instance_refs = connection_execute(
                    context_connect["value"], context_connect["object_id"]
                )
                assert [item["object_id"] for item in instance_refs] == ["create"]
                instance_request = dict(instance_refs[0]["value"])
                instance_request.update(instance_id="work", name="Work", state={"wheel": True})
                instance_connection = connection_execute(instance_request, "create")[0]
                context_targets = connection_execute(
                    context_connection["value"], context_connection["object_id"]
                )
                assert [item["object_id"] for item in context_targets] == [
                    "store", "data", "connections"
                ]
                context_token_connection = create_connection(
                    context_connection["value"],
                    "create_token",
                    "ct",
                    read=True,
                    write=True,
                )
                assert set(context_token_connection["value"]) == {
                    "context_id", "context_locator", "token", "timeout",
                }
                context_socket_connection = create_connection(
                    context_connection["value"],
                    "create_socket",
                    "cs",
                    read=True,
                    write=True,
                )
                assert set(context_socket_connection["value"]) == {
                    "context_id", "context_locator", "timeout",
                }
                context_inventory = connection_inventory(context_connection["value"])
                assert [item["object_id"] for item in context_inventory] == [
                    "token", "socket", "create_token", "create_socket"
                ]
                assert "token" not in context_inventory[0]["value"]
                assert context_inventory[1]["value"]["connection"] == (
                    context_socket_connection["value"]
                )
                assert connection_execute(
                    context_inventory[0]["value"], "token"
                ) == []
                reused_socket = select(
                    connection_execute(context_inventory[1]["value"], "socket"),
                    "connection",
                )
                assert reused_socket["value"] == context_socket_connection["value"]
                assert [
                    item["object_id"] for item in connection_execute(
                        reused_socket["value"], "connection"
                    )
                ] == ["store", "data"]

                instance_targets = connection_execute(
                    instance_connection["value"], instance_connection["object_id"]
                )
                assert [item["object_id"] for item in instance_targets] == [
                    "store", "data", "connections"
                ]
                instance_token_connection = create_connection(
                    instance_connection["value"],
                    "create_token",
                    "it",
                    read=True,
                    write=True,
                )
                instance_socket_connection = create_connection(
                    instance_connection["value"],
                    "create_socket",
                    "is",
                    read=True,
                    write=True,
                )
                assert "token" in instance_token_connection["value"]
                assert "token" not in instance_socket_connection["value"]
                context_store = next(
                    item for item in context_targets if item["object_id"] == "store"
                )
                context_data = next(
                    item for item in context_targets if item["object_id"] == "data"
                )
                context_data_connect = connection_execute(
                    context_data["value"], context_data["object_id"]
                )[0]
                context_data_refs = connection_execute(
                    context_data_connect["value"], context_data_connect["object_id"]
                )
                context_write = next(
                    item for item in context_data_refs if item["object_id"] == "write"
                )
                context_write_request = dict(context_write["value"])
                context_write_request.update(
                    key="nested", value={"wheel": [True, {"value": 3}]}
                )
                context_value = connection_execute(context_write_request, "write")
                assert context_value == [{
                    "object_id": "value",
                    "description": "Inspect the selected ROBA Data value.",
                    "value": {"wheel": [True, {"value": 3}]},
                }]
                context_list = next(
                    item for item in context_data_refs if item["object_id"] == "list"
                )
                assert connection_execute(context_list["value"], "list")[0] == {
                    "object_id": "keys",
                    "description": "Inspect the visible ROBA Data keys.",
                    "value": ["nested"],
                }
                context_read = next(
                    item for item in context_data_refs if item["object_id"] == "read"
                )
                assert connection_execute(
                    {**context_read["value"], "key": "nested"}, "read"
                )[0]["value"] == {"wheel": [True, {"value": 3}]}

                token_data = select(
                    connection_execute(
                        context_token_connection["value"], "connection"
                    ),
                    "data",
                )
                token_connect = select(
                    connection_execute(token_data["value"], "data"), "connect"
                )
                token_operations = connection_execute(
                    token_connect["value"], "connect"
                )
                token_write = select(token_operations, "write")
                connection_execute(
                    {
                        **token_write["value"],
                        "key": "through-token",
                        "value": True,
                    },
                    "write",
                )
                socket_data = select(
                    connection_execute(reused_socket["value"], "connection"),
                    "data",
                )
                socket_connect = select(
                    connection_execute(socket_data["value"], "data"), "connect"
                )
                socket_operations = connection_execute(
                    socket_connect["value"], "connect"
                )
                socket_read = select(socket_operations, "read")
                assert connection_execute(
                    {**socket_read["value"], "key": "through-token"}, "read"
                )[0]["value"] is True

                instance_store = next(
                    item for item in instance_targets if item["object_id"] == "store"
                )
                instance_data = next(
                    item for item in instance_targets if item["object_id"] == "data"
                )
                instance_data_connect = connection_execute(
                    instance_data["value"], instance_data["object_id"]
                )[0]
                instance_data_refs = connection_execute(
                    instance_data_connect["value"], instance_data_connect["object_id"]
                )
                instance_write = next(
                    item for item in instance_data_refs if item["object_id"] == "write"
                )
                written = connection_execute(
                    {**instance_write["value"], "key": "atomic", "value": 7},
                    "write",
                )[0]
                assert written["object_id"] == "value"
                assert written["value"] == 7
                assert set(written) == {"object_id", "description", "value"}
                instance_list = next(
                    item for item in instance_data_refs if item["object_id"] == "list"
                )
                assert connection_execute(instance_list["value"], "list")[0][
                    "value"
                ] == ["atomic", "wheel"]
                instance_delete_data = next(
                    item for item in instance_data_refs if item["object_id"] == "delete"
                )
                deleted = connection_execute(
                    {**instance_delete_data["value"], "key": "atomic"}, "delete"
                )[0]
                assert deleted["object_id"] == "deleted"
                assert deleted["value"] == "atomic"
                assert "token" not in deleted and "context_locator" not in deleted

                instance_token_data = select(
                    connection_execute(
                        instance_token_connection["value"], "connection"
                    ),
                    "data",
                )
                instance_token_connect = select(
                    connection_execute(
                        instance_token_data["value"], "data"
                    ),
                    "connect",
                )
                instance_token_operations = connection_execute(
                    instance_token_connect["value"], "connect"
                )
                instance_token_read = select(instance_token_operations, "read")
                assert connection_execute(
                    {**instance_token_read["value"], "key": "wheel"}, "read"
                )[0]["value"] is True
                instance_socket_data = select(
                    connection_execute(
                        instance_socket_connection["value"], "connection"
                    ),
                    "data",
                )
                instance_socket_connect = select(
                    connection_execute(
                        instance_socket_data["value"], "data"
                    ),
                    "connect",
                )
                instance_socket_operations = connection_execute(
                    instance_socket_connect["value"], "connect"
                )
                instance_socket_write = select(instance_socket_operations, "write")
                assert connection_execute(
                    {
                        **instance_socket_write["value"],
                        "key": "through-socket",
                        "value": 9,
                    },
                    "write",
                )[0]["value"] == 9

                context_store_connect = connection_execute(
                    context_store["value"], context_store["object_id"]
                )[0]
                store_children = connection_execute(
                    context_store_connect["value"], context_store_connect["object_id"]
                )
                store_work = next(
                    item for item in store_children
                    if item["object_id"] == "connection"
                    and item["value"]["instance_id"] == "work"
                )
                data_work = next(
                    item for item in context_data_refs
                    if item["object_id"] == "connection"
                    and item["value"]["instance_id"] == "work"
                )
                assert store_work["value"] == data_work["value"]
                instance_connect = connection_execute(
                    instance_store["value"], instance_store["object_id"]
                )[0]
                instance_delete = connection_execute(
                    instance_connect["value"], instance_connect["object_id"]
                )[0]
                assert connection_execute(instance_delete["value"], "delete")[0][
                    "value"
                ] == context_connection["value"]
                context_refs = connection_execute(
                    store_connect["value"], store_connect["object_id"]
                )
                selected_context = next(
                    item for item in context_refs
                    if item["object_id"] == "connection"
                    and item["value"]["context_id"] == "store"
                )
                selected_store = next(
                    item for item in connection_execute(
                        selected_context["value"], selected_context["object_id"]
                    ) if item["object_id"] == "store"
                )
                selected_connect = connection_execute(
                    selected_store["value"], selected_store["object_id"]
                )[0]
                context_delete = connection_execute(
                    selected_connect["value"], selected_connect["object_id"]
                )[0]
                assert connection_execute(context_delete["value"], "delete")[0][
                    "value"
                ] == connection_ref["value"]
                daemon_ref = next(
                    item for item in targets if item["object_id"] == "daemon"
                )
                connect_ref = connection_execute(
                    daemon_ref["value"], daemon_ref["object_id"]
                )[0]
                running_refs = connection_execute(
                    connect_ref["value"], connect_ref["object_id"]
                )
                assert [item["object_id"] for item in running_refs] == ["status", "stop"]
                status_ref = next(
                    item for item in running_refs if item["object_id"] == "status"
                )
                assert connection_execute(
                    status_ref["value"], status_ref["object_id"]
                )[0]["object_id"] == "daemon_status"
                stop_ref = next(item for item in running_refs if item["object_id"] == "stop")
                stopped_ref = connection_execute(
                    stop_ref["value"], stop_ref["object_id"]
                )[0]
                assert stopped_ref["object_id"] == "connection"
                assert stopped_ref["value"] == connection_config
                compositions.destroy_instance("wheel-connect", "roba_loom")
                app = applications.create_instance(
                    ApplicationInstanceSpec("daemon", "dix/roba/daemon", {}, root),
                    owner_scope_id="wheel",
                )
                app.api.require("start")(**config)
                assert app.api.require("status")(**config)["daemon_id"] == "wheel"
                app.api.require("stop")(**config)
                managed = applications.create_instance(
                    ApplicationInstanceSpec("managed", "dix/roba/managed", {}, root),
                    owner_scope_id="wheel",
                )
                managed_result = managed.api.require("start")(**config)
                assert managed_result["control_context"] == "dix.control"
                context_app = applications.create_instance(
                    ApplicationInstanceSpec("context", "dix/roba/context", {}, root),
                    owner_scope_id="wheel",
                )
                created = context_app.api.require("create")(
                    context_id="data", **config,
                )
                assert any(item["id"] == "data" for item in context_app.api.require("list")(**config))
                owner = context_app.api.require("credentials")(
                    context_id="data", **config,
                )["owner_token"]
                locator = str(created["context_locator"])
                from roba import RobaClient
                native_enumeration = RobaClient(env={}).context(locator=locator, token=owner)
                assert native_enumeration.keys() == []
                assert native_enumeration.instances() == []
                instance_app = applications.create_instance(
                    ApplicationInstanceSpec("instance", "dix/roba/instance", {}, root),
                    owner_scope_id="wheel",
                )
                assert instance_app.api.require("create")(
                    locator=locator, token=owner, instance_id="from-app",
                    state_json='{"value":3}',
                )["id"] == "from-app"
                metadata = native_enumeration.instances()
                assert [item["id"] for item in metadata] == ["from-app"]
                assert set(metadata[0]) == {"id", "name", "created_at", "updated_at"}
                assert native_enumeration.with_scope("id:from-app").instances() == metadata
                assert native_enumeration.with_scope("id:from-app").keys() == ["value"]
                assert instance_app.api.require("snapshot")(
                    locator=locator, token=owner, instance_id="from-app",
                )["state"] == {"value": 3}
                assert instance_app.api.require("delete")(
                    locator=locator, token=owner, instance_id="from-app",
                )["deleted"] == "from-app"
                assert cli.api.require("main")([
                    "instance", "create", "--locator", locator, "--token", owner,
                    "--instance_id", "from-cli", "--state_json", '{"via":"wheel"}',
                ]) == 0
                assert cli.api.require("main")([
                    "instance", "snapshot", "--locator", locator, "--token", owner,
                    "--instance_id", "from-cli",
                ]) == 0
                assert cli.api.require("main")([
                    "instance", "delete", "--locator", locator, "--token", owner,
                    "--instance_id", "from-cli",
                ]) == 0
                token_app = applications.create_instance(
                    ApplicationInstanceSpec("token", "dix/roba/token", {}, root),
                    owner_scope_id="wheel",
                )
                writer = token_app.api.require("create")(
                    locator=locator, token=owner, token_id="writer", write=["context"],
                )
                assert writer["access"] == {"context": ["write"]}
                data_app = applications.create_instance(
                    ApplicationInstanceSpec("data", "dix/roba/data", {}, root),
                    owner_scope_id="wheel",
                )
                data_app.api.require("set")(
                    locator=locator, token=writer["token"], key="wheel-proof",
                    value_json="true",
                )
                assert json.loads(data_app.api.require("get")(
                    locator=locator, token=owner, key="wheel-proof",
                )) is True
                socket_app = applications.create_instance(
                    ApplicationInstanceSpec("socket", "dix/roba/socket", {}, root),
                    owner_scope_id="wheel",
                )
                socket = socket_app.api.require("create")(
                    locator=locator, token=owner, socket_id="inbox", write=["context"],
                )
                data_app.api.require("set")(
                    locator=f"unix:{socket['socket']}", key="socket-proof",
                    value_json='"ok"',
                )
                assert json.loads(data_app.api.require("get")(
                    locator=locator, token=owner, key="socket-proof",
                )) == "ok"
                roba.stop_daemon(
                    daemon="id:wheel",
                    env={
                        "ROBA_RUNTIME_ROOT": str(root / "runtime"),
                        "ROBA_LOGS_ROOT": str(root / "logs"),
                    },
                )
            print(f"roba-version={roba.__version__}")
            print("wheel-roba-module=ok")
            '''
        )
    )
    executed = _run(str(python), str(script), cwd=output)
    _require(executed)
    assert "wheel-roba-module=ok" in executed.stdout
    print("wheel-roba-module=ok")
    print(f"roba-wheel={roba_wheel.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
