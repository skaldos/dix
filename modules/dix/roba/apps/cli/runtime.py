from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Protocol

from dix.core.application import ApplicationApi, ApplicationRuntimeContext


class TyperApi(Protocol):
    def require(self, function_id: str) -> Callable[..., object]: ...


class Runtime:
    """Own one small scriptable Typer projection for the ROBA daemon application."""

    def __init__(
        self,
        *,
        context: ApplicationRuntimeContext,
        config: Mapping[str, object],
        typer: TyperApi,
        daemon: ApplicationApi,
        control: ApplicationApi,
        managed: ApplicationApi,
        context_app: ApplicationApi,
        data: ApplicationApi,
        token: ApplicationApi,
        socket: ApplicationApi,
        instance: ApplicationApi,
    ) -> None:
        self.context = context
        self.config = config
        self.typer = typer
        self.daemon = daemon
        self.control = control
        self.managed = managed
        self.context_app = context_app
        self.data = data
        self.token = token
        self.socket = socket
        self.instance = instance

    def main(self, argv: Sequence[str]) -> int:
        """Run the explicit DIX ROBA daemon CLI."""
        result = self.typer.require("invoke")(
            name="dix-roba-cli",
            targets={
                "daemon": self.daemon,
                "control": self.control,
                "managed": self.managed,
                "context": self.context_app,
                "data": self.data,
                "token": self.token,
                "socket": self.socket,
                "instance": self.instance,
            },
            argv=argv,
        )
        if type(result) is not int:
            raise TypeError("Typer invoke must return an integer exit code")
        return result
