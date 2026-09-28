from __future__ import annotations

import os
import subprocess
import sys
import textwrap
from pathlib import Path

EXPECTED_ROBA_COMMIT = "4c0b6b970338dc24a142579c9377f0a20dfe604a"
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
                loom_config = {**config, "daemon_id": "wheel-loom"}
                loom = compositions.create_instance(
                    CompositionInstanceSpec(
                        "daemon_loom", "dix/roba/daemon_loom", {}, root,
                    ),
                    owner_scope_id="wheel-loom",
                )
                loom_execute = loom.api.require("execute")
                daemon_ref = loom_execute(loom_config)[0]
                start_ref = loom_execute(
                    daemon_ref["value"], daemon_ref["object_id"]
                )[0]
                connection_ref = loom_execute(
                    start_ref["value"], start_ref["object_id"]
                )[0]
                assert isinstance(connection_ref["value"]["control_token"], str)
                daemon_ref = loom_execute(
                    connection_ref["value"], connection_ref["object_id"]
                )[0]
                running_refs = loom_execute(
                    daemon_ref["value"], daemon_ref["object_id"]
                )
                assert [item["object_id"] for item in running_refs] == ["status", "stop"]
                stop_ref = next(item for item in running_refs if item["object_id"] == "stop")
                loom_execute(stop_ref["value"], stop_ref["object_id"])
                compositions.destroy_instance("wheel-loom", "daemon_loom")
                connection_config = {**config, "daemon_id": "wheel-connect"}
                connection_loom = compositions.create_instance(
                    CompositionInstanceSpec(
                        "roba_loom", "dix/roba/loom", {}, root,
                    ),
                    owner_scope_id="wheel-connect",
                )
                connection_execute = connection_loom.api.require("execute")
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
                assert [item["object_id"] for item in targets] == ["daemon", "control"]
                capability = connection_ref["value"]
                control = roba.RobaClient(
                    env={
                        "ROBA_RUNTIME_ROOT": loom_config["runtime_root"],
                        "ROBA_LOGS_ROOT": loom_config["logs_root"],
                    },
                    timeout=loom_config["timeout"],
                ).control(
                    locator=f"unix:{capability['control_socket']}",
                    token=capability["control_token"],
                )
                control.context_create(context_id="zeta", name="Zeta")
                control.context_create(context_id="alpha", name="Alpha")
                control_ref = next(
                    item for item in targets if item["object_id"] == "control"
                )
                control_connect = connection_execute(
                    control_ref["value"], control_ref["object_id"]
                )[0]
                context_refs = connection_execute(
                    control_connect["value"], control_connect["object_id"]
                )
                assert [item["object_id"] for item in context_refs] == [
                    "context", "context",
                ]
                assert [item["value"]["context_id"] for item in context_refs] == [
                    "alpha", "zeta",
                ]
                assert connection_execute(
                    context_refs[0]["value"], context_refs[0]["object_id"]
                ) == []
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
                instance_app = applications.create_instance(
                    ApplicationInstanceSpec("instance", "dix/roba/instance", {}, root),
                    owner_scope_id="wheel",
                )
                assert instance_app.api.require("create")(
                    locator=locator, token=owner, instance_id="from-app",
                    state_json='{"value":3}',
                )["id"] == "from-app"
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
