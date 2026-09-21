from __future__ import annotations

from collections.abc import Mapping


class Runtime:
    def __init__(
        self,
        *,
        context: object,
        config: Mapping[str, object],
        strand: object,
        context_access: object,
    ) -> None:
        self.strand, self.access = strand, context_access

    def execute(self, value: object) -> dict[str, str]:
        processed = self.strand.require("process_input")(value)
        result = self.access.require("resolve")(processed)
        return self.strand.require("process_output")(result)
