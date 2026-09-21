from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from dix.bootstrap import build_launcher

REPOSITORY = Path(__file__).resolve().parents[1]
SPEC = REPOSITORY / "examples" / "launchers" / "dix_roba.toml"


def _run(
    launcher: Path,
    *arguments: str,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(launcher), *arguments],
        cwd=REPOSITORY,
        env={**os.environ, **(env or {}), "PYTHONPATH": str(REPOSITORY / "src")},
        text=True,
        capture_output=True,
        check=False,
    )


def test_cli_projects_named_daemon_options_and_uses_explicit_config(tmp_path: Path) -> None:
    launcher = build_launcher(SPEC, tmp_path / "dix_roba.py")
    help_result = _run(launcher, "daemon", "start", "--help")
    assert help_result.returncode == 0
    for option in ("--daemon_id", "--runtime_root", "--logs_root", "--timeout"):
        assert option in help_result.stdout
    assert "DIX_ROBA_DAEMON_START_DAEMON_ID" in help_result.stdout

    control_help = _run(launcher, "control", "create_context", "--help")
    assert control_help.returncode == 0, control_help.stderr
    for option in (
        "--context_id",
        "--daemon_id",
        "--runtime_root",
        "--logs_root",
        "--timeout",
    ):
        assert option in control_help.stdout
    assert "DIX_ROBA_CONTROL_CREATE_CONTEXT" in control_help.stdout

    bootstrap_help = _run(launcher, "control", "bootstrap", "--help")
    assert bootstrap_help.returncode == 0, bootstrap_help.stderr
    for option in ("--control_locator", "--control_token", "--daemon_id"):
        assert option in bootstrap_help.stdout

    managed_help = _run(launcher, "managed", "start", "--help")
    assert managed_help.returncode == 0, managed_help.stderr
    for option in ("--daemon_id", "--runtime_root", "--logs_root", "--timeout"):
        assert option in managed_help.stdout

    root = Path(tempfile.mkdtemp(prefix="dix-roba-"))
    environment_root = root / "environment"
    environment = {
        "DIX_ROBA_RUNTIME_ROOT": str(environment_root / "runtime"),
        "DIX_ROBA_LOGS_ROOT": str(environment_root / "logs"),
    }
    config = (
        "--daemon_id",
        "cli-test",
        "--runtime_root",
        str(root / "runtime"),
        "--logs_root",
        str(root / "logs"),
        "--timeout",
        "5",
    )
    started = _run(launcher, "daemon", "start", *config, env=environment)
    assert started.returncode == 0, started.stderr
    assert str(root / "runtime") in started.stdout
    assert str(environment_root) not in started.stdout
    try:
        status = _run(launcher, "daemon", "status", *config, env=environment)
        assert status.returncode == 0, status.stderr
        assert "cli-test" in status.stdout
    finally:
        stopped = _run(launcher, "daemon", "stop", *config, env=environment)
    assert stopped.returncode == 0, stopped.stderr
    shutil.rmtree(root, ignore_errors=True)


def test_cli_uses_shared_dix_roba_root_defaults_across_processes(tmp_path: Path) -> None:
    launcher = build_launcher(SPEC, tmp_path / "dix_roba.py")
    root = Path(tempfile.mkdtemp(prefix="dix-env-", dir="/tmp"))
    runtime_root = root / "runtime"
    logs_root = root / "logs"
    environment = {
        "DIX_ROBA_RUNTIME_ROOT": str(runtime_root),
        "DIX_ROBA_LOGS_ROOT": str(logs_root),
    }

    started = _run(launcher, "managed", "start", env=environment)
    assert started.returncode == 0, started.stderr
    assert str(runtime_root) in started.stdout
    try:
        status = _run(launcher, "daemon", "status", env=environment)
        assert status.returncode == 0, status.stderr
        assert str(runtime_root) in status.stdout
    finally:
        stopped = _run(launcher, "daemon", "stop", env=environment)
    assert stopped.returncode == 0, stopped.stderr
    shutil.rmtree(root, ignore_errors=True)


def test_manager_cli_json_and_explicit_socket_access(tmp_path):
    import ast
    import json

    launcher = build_launcher(SPEC, tmp_path / "manager-cli.py")
    with tempfile.TemporaryDirectory(prefix="dmc-") as temp:
        env = {"DIX_ROBA_RUNTIME_ROOT": temp + "/r", "DIX_ROBA_LOGS_ROOT": temp + "/l"}
        result = _run(
            launcher, "managed", "start", "--manager_id", "m", "--context_id", "data", env=env
        )
        assert result.returncode == 0  # Do not echo a credential-bearing startup result.
        try:
            start = ast.literal_eval(result.stdout)
            assignment = start["assignment"]["assignment_id"]
            listing = _run(launcher, "manager", "list", env=env)
            assert listing.returncode == 0
            assert "roba1." not in listing.stdout
            direct = _run(
                launcher,
                "access",
                "from_manager",
                "--manager_socket",
                start["manager"]["manager_socket"],
                "--assignment_id",
                assignment,
                env={"DIX_ROBA_RUNTIME_ROOT": temp + "/nonexistent"},
            )
            assert direct.returncode == 0
            access = ast.literal_eval(direct.stdout)
            assert access["context_locator"].startswith("unix:")
            assert access["token"].startswith("roba1.")
            file = tmp_path / "request.json"
            file.write_text(json.dumps({"detach": {"assignment_id": assignment}}))
            result = _run(launcher, "manager", "apply", "--file", str(file), env=env)
            assert result.returncode == 0
            assert ast.literal_eval(result.stdout)["detach"]["attached"] is False
            result = _run(launcher, "manager", "get", "--assignment_id", assignment, env=env)
            assert result.returncode == 0
            assert not ast.literal_eval(result.stdout)["attached"]
            result = _run(
                launcher, "manager", "credentials", "--assignment_id", assignment, env=env
            )
            assert ast.literal_eval(result.stdout) == access
            file.write_text('{"token":"private-marker", invalid}')
            result = _run(launcher, "manager", "apply", "--file", str(file), env=env)
            assert result.returncode != 0
            assert "private-marker" not in result.stdout + result.stderr
        finally:
            assert _run(launcher, "daemon", "stop", env=env).returncode == 0
