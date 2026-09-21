from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from dix.bootstrap import build_launcher

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "examples/launchers/dix_roba.toml"


def _run(launcher: Path, environment: dict[str, str], *args: str):
    return subprocess.run(
        [sys.executable, str(launcher), *args], cwd=ROOT,
        env={**os.environ, **environment, "PYTHONPATH": str(ROOT / "src")},
        text=True, capture_output=True, check=False,
    )


def _success(result):
    assert result.returncode == 0, result.stderr
    return ast.literal_eval(result.stdout.strip())


def test_typed_cli_uses_norn_and_native_token_socket_capabilities(tmp_path: Path) -> None:
    launcher = build_launcher(SPEC, tmp_path / "dix_roba.py")
    with TemporaryDirectory(prefix="dx164-") as raw:
        environment = {
            "DIX_ROBA_RUNTIME_ROOT": raw + "/r",
            "DIX_ROBA_LOGS_ROOT": raw + "/l",
        }
        _success(_run(launcher, environment, "managed", "start"))
        try:
            context = _success(_run(
                launcher, environment, "context", "create", "--context_id", "sample",
            ))
            locator = str(context["context_locator"])
            owner = str(context["owner_token"])
            listed = _success(_run(launcher, environment, "context", "list"))
            assert any(record["id"] == "sample" for record in listed)
            assert all("owner_token" not in record for record in listed)
            credentials = _success(_run(
                launcher, environment, "context", "credentials", "--context_id", "sample",
            ))
            assert credentials["owner_token"] == owner

            writer = _success(_run(
                launcher, environment, "token", "create", "--locator", locator,
                "--token", owner, "--token_id", "writer", "--write", "context",
            ))
            assert writer["access"] == {"context": ["write"]}
            both = _success(_run(
                launcher, environment, "token", "create", "--locator", locator,
                "--token", owner, "--token_id", "both", "--read", "context",
                "--write", "context", "--write", "context",
            ))
            assert both["access"] == {"context": ["read", "write"]}
            assert any(record["id"] == "both" for record in _success(_run(
                launcher, environment, "token", "list", "--locator", locator,
                "--token", owner,
            )))
            assert "token" not in _success(_run(
                launcher, environment, "token", "info", "--locator", locator,
                "--token", owner, "--token_id", "both",
            ))
            writer_access = str(writer["token"])
            for raw_value, expected in (
                ('"hello"', "hello"), ("123", 123), ("true", True),
                ('[1,2]', [1, 2]), ('{"a":1}', {"a": 1}), ("null", None),
            ):
                _success(_run(
                    launcher, environment, "data", "set", "--locator", locator,
                    "--token", writer_access, "--key", "value", "--value_json", raw_value,
                ))
                value = _run(
                    launcher, environment, "data", "get", "--locator", locator,
                    "--token", owner, "--key", "value",
                )
                assert value.returncode == 0
                assert json.loads(value.stdout.strip()) == expected
            for malformed in ("{bad", "NaN"):
                bad = _run(
                    launcher, environment, "data", "set", "--locator", locator,
                    "--token", writer_access, "--key", "value", "--value_json", malformed,
                )
                assert bad.returncode != 0
                assert "value_json must be valid JSON" in bad.stderr
            value = _run(
                launcher, environment, "data", "get", "--locator", locator,
                "--token", owner, "--key", "value",
            )
            assert value.returncode == 0
            assert json.loads(value.stdout.strip()) is None
            assert _run(
                launcher, environment, "data", "get", "--locator", locator,
                "--token", writer_access, "--key", "value",
            ).returncode != 0
            ambient = {
                **environment,
                "ROBA_CTX_TOKEN": owner,
                "ROBA_SCOPE": "id:some-other-instance",
            }
            assert _run(
                launcher, ambient, "data", "get", "--locator", locator,
                "--key", "value",
            ).returncode != 0
            _success(_run(
                launcher, environment, "data", "set", "--locator", locator,
                "--token", writer_access, "--key", "for-delete", "--value_json", "1",
            ))
            assert _success(_run(
                launcher, environment, "data", "delete", "--locator", locator,
                "--token", writer_access, "--key", "for-delete",
            ))["deleted"] == "for-delete"
            assert _success(_run(
                launcher, environment, "token", "access", "--locator", locator,
                "--token", owner, "--token_id", "both", "--read", "context",
            ))["access"] == {"context": ["read"]}
            assert _success(_run(
                launcher, environment, "token", "delete", "--locator", locator,
                "--token", owner, "--token_id", "both",
            ))["deleted"] == "both"

            socket = _success(_run(
                launcher, environment, "socket", "create", "--locator", locator,
                "--token", owner, "--socket_id", "inbox", "--write", "context",
            ))
            socket_locator = "unix:" + str(socket["socket"])
            assert any(record["id"] == "inbox" for record in _success(_run(
                launcher, environment, "socket", "list", "--locator", locator,
                "--token", owner,
            )))
            assert "token" not in _success(_run(
                launcher, environment, "socket", "info", "--locator", locator,
                "--token", owner, "--socket_id", "inbox",
            ))
            _success(_run(
                launcher, environment, "data", "set", "--locator", socket_locator,
                "--key", "from-socket", "--value_json", '"ok"',
            ))
            value = _run(
                launcher, environment, "data", "get", "--locator", locator,
                "--token", owner, "--key", "from-socket",
            )
            assert value.returncode == 0
            assert json.loads(value.stdout.strip()) == "ok"
            assert _success(_run(
                launcher, environment, "socket", "access", "--locator", locator,
                "--token", owner, "--socket_id", "inbox", "--read", "context",
            ))["access"] == {"context": ["read"]}
            assert _success(_run(
                launcher, environment, "socket", "delete", "--locator", locator,
                "--token", owner, "--socket_id", "inbox",
            ))["deleted"] == "inbox"
        finally:
            _success(_run(launcher, environment, "daemon", "stop"))
