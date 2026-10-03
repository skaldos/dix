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
            "dix/roba/daemon_loom", "dix/roba/loom",
            "object_id", "description", "value",
        ):
            assert concept in text
        for obsolete in (
            "from_manager", "assignment_id", "manager apply", "manager_id",
        ):
            assert obsolete not in text
        assert f"modules/dix/roba/{name}" in (ROOT / root_name).read_text()


def _repl_snippet(path: Path) -> str:
    text = path.read_text()
    start = text.index("exec(r'''")
    end = text.index("\n''')", start) + len("\n''')")
    return text[start:end]


def test_bilingual_daemon_loom_repl_is_identical_and_runs_without_secret_output() -> None:
    english = _repl_snippet(ROOT / "modules/dix/roba/README.md")
    german = _repl_snippet(ROOT / "modules/dix/roba/README.de.md")
    assert english == german

    completed = subprocess.run(
        [sys.executable, "-c", english],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert "entry: daemon" in completed.stdout
    assert "stopped offer: start" in completed.stdout
    assert "connection: connection str True" in completed.stdout
    assert "running offers: ['status', 'stop']" in completed.stdout
    assert "status: daemon_status 0" in completed.stdout
    assert "after stop: daemon" in completed.stdout
    assert "roba-control1" not in completed.stdout
    assert "roba-control1" not in completed.stderr


def _connection_repl_snippet(path: Path) -> str:
    text = path.read_text()
    marker = "<!-- ROBA_CONNECTION_LOOM_REPL -->"
    section = text.index(marker)
    start = text.index("exec(r'''", section)
    end = text.index("\n''')", start) + len("\n''')")
    return text[start:end]


def test_bilingual_connection_loom_repl_is_identical_and_runs_without_secret_output() -> None:
    english = _connection_repl_snippet(ROOT / "modules/dix/roba/README.md")
    german = _connection_repl_snippet(ROOT / "modules/dix/roba/README.de.md")
    assert english == german

    completed = subprocess.run(
        [sys.executable, "-c", english],
        cwd=ROOT,
        text=True,
        input="\n" * 15,
        capture_output=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert "entry: connection" in completed.stdout
    assert "target: daemon" in completed.stdout
    assert "resolver: connect" in completed.stdout
    assert "stopped offers: ['start']" in completed.stdout
    assert "capability: connection str True" in completed.stdout
    assert "targets: ['daemon', 'control']" in completed.stdout
    assert "empty contexts: []" in completed.stdout
    assert "created fixtures: zeta alpha" in completed.stdout
    assert "context refs: ['context', 'context']" in completed.stdout
    assert "contexts: ['alpha', 'zeta']" in completed.stdout
    assert "forbidden fields present: []" in completed.stdout
    assert "terminal: []" in completed.stdout
    assert "running offers: ['status', 'stop']" in completed.stdout
    assert "status: daemon_status 2" in completed.stdout
    assert "after stop: connection ['daemon_id', 'logs_root', 'runtime_root', 'timeout']" in completed.stdout
    assert "control token retained: False" in completed.stdout
    assert "<redacted>" in completed.stdout
    assert "STEP 15 — Destroy the DIX graph and temporary workspace" in completed.stdout
    assert "composition destroyed" in completed.stdout
    assert "temporary workspace removed" in completed.stdout
    assert "roba-control1" not in completed.stdout
    assert "roba-control1" not in completed.stderr
