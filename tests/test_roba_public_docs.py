from __future__ import annotations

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
        ):
            assert concept in text
        for obsolete in (
            "from_manager", "assignment_id", "manager apply", "manager_id",
        ):
            assert obsolete not in text
        assert f"modules/dix/roba/{name}" in (ROOT / root_name).read_text()
