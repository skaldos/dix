from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Protocol

from dix.core.application import ApplicationRuntimeContext


class OperationsApi(Protocol):
    def require(self, function_id: str) -> Callable[..., object]: ...


class Runtime:
    """Expose native ROBA principal functions with repeatable resource options."""

    def __init__(self, *, context: ApplicationRuntimeContext,
                 config: Mapping[str, object], operations: OperationsApi) -> None:
        self.context = context
        self.config = config
        self.operations = operations

    def create(self, *, locator: str, socket_id: str, token: str | None = None,
               name: str = "", read: list[str] | None = None,
               write: list[str] | None = None, manage: list[str] | None = None,
               grant: list[str] | None = None, timeout: float = 5.0) -> object:
        return self._invoke("create", locator=locator, token=token,
                            socket_id=socket_id, name=name,
                            read=read or [], write=write or [],
                            manage=manage or [], grant=grant or [], timeout=timeout)

    def list(self, *, locator: str, token: str | None = None,
             timeout: float = 5.0) -> object:
        return self._invoke("list", locator=locator, token=token, timeout=timeout)

    def info(self, *, locator: str, socket_id: str, token: str | None = None,
             timeout: float = 5.0) -> object:
        return self._invoke("info", locator=locator, token=token,
                            socket_id=socket_id, timeout=timeout)

    def access(self, *, locator: str, socket_id: str, token: str | None = None,
               read: list[str] | None = None, write: list[str] | None = None,
               manage: list[str] | None = None, grant: list[str] | None = None,
               timeout: float = 5.0) -> object:
        return self._invoke("access", locator=locator, token=token,
                            socket_id=socket_id, read=read or [], write=write or [],
                            manage=manage or [], grant=grant or [], timeout=timeout)

    def delete(self, *, locator: str, socket_id: str, token: str | None = None,
               timeout: float = 5.0) -> object:
        return self._invoke("delete", locator=locator, token=token,
                            socket_id=socket_id, timeout=timeout)

    def _invoke(self, action: str, *, locator: str, token: str | None,
                socket_id: str = "", name: str = "", read: list[str] | None = None,
                write: list[str] | None = None, manage: list[str] | None = None,
                grant: list[str] | None = None, timeout: float) -> object:
        request: dict[str, object] = {
            "context_access": {"context_locator": locator, "token": token},
            "timeout": timeout,
        }
        if action != "list":
            request["socket_id"] = socket_id
        if action == "create":
            request["name"] = name
        if action in {"create", "access"}:
            request.update(read=read or [], write=write or [],
                           manage=manage or [], grant=grant or [])
        result = self.operations.require("execute")({action: request})
        if not isinstance(result, Mapping) or action not in result:
            raise TypeError("socket operation must return the requested result")
        return result[action]
