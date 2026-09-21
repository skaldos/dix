from __future__ import annotations

from collections.abc import Mapping

from roba.identifiers import validate_identifier

_FIELDS = {
    "create": (("manager_id",), {"name": ""}),
    "create_context": (
        ("manager_id", "context_id"),
        {"name": "", "access_kind": "owner", "capabilities": []},
    ),
    "assign": (("manager_id", "context_id"), {"access_kind": "owner", "capabilities": []}),
    "rebind": (("assignment_id", "manager_id"), {}),
    "detach": (("assignment_id",), {}),
}


class Runtime:
    """One locally configured request shape, never request-selected executable code."""

    def __init__(self, *, context: object, config: Mapping[str, object], strand: object) -> None:
        self.strand = strand
        operation = config.get("operation")
        if not isinstance(operation, str) or operation not in _FIELDS:
            raise ValueError("manager request requires a known operation")
        self.required, self.defaults = _FIELDS[operation]

    def execute(self, value: object) -> dict[str, object]:
        processed = self.strand.require("process_input")(value)
        if set(processed) - set(self.required) - set(self.defaults):
            raise ValueError("unexpected manager request fields")
        if not set(self.required) <= set(processed):
            raise ValueError("missing manager request fields")
        result = {**self.defaults, **processed}
        for key in self.required:
            try:
                if not isinstance(result[key], str):
                    raise TypeError
                validate_identifier(result[key], label=key)
            except (TypeError, ValueError):
                raise ValueError(f"invalid {key}") from None
        if "name" in result and not isinstance(result["name"], str):
            raise TypeError("name must be a string")
        if "access_kind" in result:
            kind, caps = result["access_kind"], result["capabilities"]
            if kind not in ("owner", "token"):
                raise ValueError("access_kind must be owner or token")
            if not isinstance(caps, list) or any(
                not isinstance(c, str) or c not in {"read", "write", "manage", "grant"}
                for c in caps
            ):
                raise ValueError("capabilities must be a list of Context capabilities")
            if (kind == "owner" and caps) or (kind == "token" and not caps):
                raise ValueError("owner requires no capabilities; token requires capabilities")
            normalized = set(caps)
            if "write" in normalized:
                normalized.add("read")
            result["capabilities"] = sorted(normalized)
        return self.strand.require("process_output")(result)
