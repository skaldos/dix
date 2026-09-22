from __future__ import annotations

from collections.abc import Mapping


class Runtime:
    """Validate one native Instance request at a Norn Strand boundary."""

    def __init__(self, *, context: object, config: Mapping[str, object], strand: object) -> None:
        self.strand = strand

    def execute(self, value: object) -> object:
        processed = self.strand.require("process_input")(value)
        return self.strand.require("process_output")(processed)
