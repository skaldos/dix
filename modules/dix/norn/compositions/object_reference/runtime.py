from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol


class StrandApi(Protocol):
    def require(self, function_id: str) -> object: ...


class Runtime:
    """Materialize the one closed reference shape used by Loom."""

    def __init__(
        self,
        *,
        context: object,
        config: Mapping[str, object],
        strand: StrandApi,
    ) -> None:
        self.strand = strand

    def execute(self, value: object) -> dict[str, object]:
        process_input = self.strand.require("process_input")
        process_output = self.strand.require("process_output")
        if not callable(process_input) or not callable(process_output):
            raise TypeError("object reference strand functions must be callable")
        materialized = process_input(value)
        result = process_output(materialized)
        if not isinstance(result, dict):
            raise TypeError("object reference strand must return a dictionary")
        object_id = result.get("object_id")
        description = result.get("description")
        if not isinstance(object_id, str) or not object_id.strip():
            raise ObjectReferenceValueError("object_id must be a non-empty string")
        if not isinstance(description, str) or not description.strip():
            raise ObjectReferenceValueError("description must be a non-empty string")
        return result


class ObjectReferenceValueError(ValueError):
    """Raised when an otherwise structural reference has an empty identity field."""
