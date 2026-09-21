from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).parents[1]


def test_bilingual_manager_docs_cover_explicit_contract_and_parseable_requests():
    for name in ("README.md", "README.de.md"):
        path = ROOT / "modules/dix/roba" / name
        text = path.read_text()
        assert text.count("```") % 2 == 0
        for command in (
            "managed start",
            "manager list",
            "manager get",
            "access from_manager",
            "manager apply",
            "daemon stop",
        ):
            assert command in text
        for word in (
            "context_access",
            "manager_request",
            "assignment_id",
            "rebind",
            "detach",
            "grant",
            "write",
            "DIX_ROBA_RUNTIME_ROOT",
            "DIX_ROBA_LOGS_ROOT",
        ):
            assert word in text
        documents = re.findall(r"```json\n(.*?)\n```", text, re.DOTALL)
        assert len(documents) == 2
        for document in documents:
            assert isinstance(json.loads(document), dict)
        assert f"modules/dix/roba/{name}" in (ROOT / name).read_text()
