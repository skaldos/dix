from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Protocol


class Api(Protocol):
    def require(self, function_id: str) -> Callable[..., object]: ...


class Runtime:
    """Expose the closed daemon connection Strand."""

    def __init__(self, *, context: object, config: Mapping[str, object], strand: Api) -> None:
        self.strand = strand

    def execute(self, value: object) -> dict[str, object]:
        materialized = self.strand.require("process_input")(value)
        result = self.strand.require("process_output")(materialized)
        if not isinstance(result, dict):
            raise TypeError("daemon connection strand must return a dictionary")
        return result
