from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parents[1]


def test_bilingual_roba_docs_cover_reduced_capability_contract() -> None:
    for name, root_name in (("README.md", "README.md"),
                            ("README.de.md", "README.de.md")):
        text = (ROOT / "modules/dix/roba" / name).read_text()
        assert text.count("```") % 2 == 0
        for command in (
            "managed start", "context create", "context list", "context credentials",
            "token create", "socket create", "data set", "data get", "daemon stop",
            "instance create", "instance snapshot", "instance delete",
        ):
            assert command in text
        for concept in (
            "dix/roba/context_access", "dix/roba/state", "--value_json",
            "--write context", "dix-roba-cli", "DIX_ROBA_RUNTIME_ROOT",
            "DIX_ROBA_LOGS_ROOT", "grant",
            "dix/roba/instance", "--state_json",
            "dix/roba/loom",
            "object_id", "description", "value",
            "connections", "create_token", "create_socket",
        ):
            assert concept in text
        for obsolete in (
            "from_manager", "assignment_id", "manager apply", "manager_id",
        ):
            assert obsolete not in text
        assert f"modules/dix/roba/{name}" in (ROOT / root_name).read_text()


def _loom_repl_snippet(path: Path) -> str:
    text = path.read_text()
    marker = "<!-- ROBA_CONNECTION_LOOM_REPL -->"
    section = text.index(marker)
    start = text.index("exec(r'''", section)
    end = text.index("\n''')", start) + len("\n''')")
    return text[start:end]


def test_bilingual_roba_loom_repl_is_identical_and_shows_ephemeral_credentials() -> None:
    english = _loom_repl_snippet(ROOT / "modules/dix/roba/README.md")
    german = _loom_repl_snippet(ROOT / "modules/dix/roba/README.de.md")
    assert english == german

    completed = subprocess.run(
        [sys.executable, "-c", english],
        cwd=ROOT,
        text=True,
        input="\n" * 50,
        capture_output=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert "entry: connection" in completed.stdout
    assert "stopped offers: ['start']" in completed.stdout
    assert "targets: ['daemon', 'store', 'data']" in completed.stdout
    assert "direct context targets: ['store', 'data', 'connections']" in completed.stdout
    assert "direct instance targets: ['store', 'data', 'connections']" in completed.stdout
    assert "created token connection has secret: True" in completed.stdout
    assert "created socket connection has token: False" in completed.stdout
    assert (
        "context connection inventory: [('token', 'pair'), ('socket', 'pair'), "
        "('create_token', ''), ('create_socket', '')]"
    ) in completed.stdout
    assert "existing token has secret: False" in completed.stdout
    assert "existing token terminal: []" in completed.stdout
    assert "existing socket connection reused: True" in completed.stdout
    assert "tokenless socket targets: ['store', 'data']" in completed.stdout
    assert (
        "instance connection inventory: [('token', 'ip'), ('socket', 'ip'), "
        "('create_token', ''), ('create_socket', '')]"
    ) in completed.stdout
    assert "socket readback: {'usable': True}" in completed.stdout
    assert "scoped instance readback: {'items': [1, 2]}" in completed.stdout
    assert "expected token-at-socket rejection: TransportError" in completed.stdout
    assert "owner context offers: ['connection', 'list', 'read', 'write', 'delete']" in completed.stdout
    assert "context keys only: ['atomic', 'nested', 'scoped-token']" in completed.stdout
    assert "nested value: {'items': [1, {'ok': True}]}" in completed.stdout
    assert "'context-ro': ['list', 'read']" in completed.stdout
    assert "'context-wo': ['write', 'delete']" in completed.stdout
    assert "'instance-ro': ['list', 'read']" in completed.stdout
    assert "'instance-wo': ['write', 'delete']" in completed.stdout
    assert "'instance-rw': ['list', 'read', 'write', 'delete']" in completed.stdout
    assert "instance nested value: {'items': [1, 2]}" in completed.stdout
    assert "expected revoked-access rejection: TransportError" in completed.stdout
    assert "expected stale-key rejection: StateKeyNotFound" in completed.stdout
    assert "context Store/Data equal: True" in completed.stdout
    assert "instance Store/Data equal: True" in completed.stdout
    assert "after stop: connection ['daemon_id', 'logs_root', 'runtime_root', 'timeout']" in completed.stdout
    assert "control token retained: False" in completed.stdout
    assert completed.stdout.count("clean up:\n> \n") == 36
    assert "<redacted>" not in completed.stdout
    assert "roba-control1" in completed.stdout
    assert "'token': 'roba1." in completed.stdout
    assert "STEP 36 — Destroy the DIX graph and temporary workspace" in completed.stdout
    assert "composition destroyed: token_mutation" in completed.stdout
    assert "composition destroyed: roba_loom" in completed.stdout
    assert "temporary workspace removed" in completed.stdout
    assert "roba-control1" not in completed.stderr
    assert "roba1.owner" not in completed.stderr
    assert "roba1.token" not in completed.stderr
