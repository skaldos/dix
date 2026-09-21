from __future__ import annotations

from collections.abc import Mapping


class Runtime:
    def __init__(
        self, *, context: object, config: Mapping[str, object], context_access: object
    ) -> None:
        self.context_access = context_access

    def from_manager(self, *, manager_socket: str, assignment_id: str) -> dict[str, str]:
        return self.context_access.require("from_manager")(manager_socket, assignment_id)
