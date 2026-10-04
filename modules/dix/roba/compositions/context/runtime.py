from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Protocol

from roba import ContextApi, ResourceNotFound, RobaClient, create_context, principal_socket
from roba.transport import validate_timeout

from dix.core.composition import CompositionRuntimeContext

CONTROL_CONTEXT_ID = "dix.control"


class ContextCleanupError(RuntimeError):
    """Preserve a primary creation failure plus attempted cleanup failures."""

    def __init__(self, primary: Exception, steps: list[str]) -> None:
        self.primary = primary
        self.cleanup_failures = tuple(steps)
        super().__init__(
            f"context operation failed ({type(primary).__name__}); "
            f"cleanup failures: {' | '.join(steps)}"
        )


class ControlApi(Protocol):
    def require(self, function_id: str) -> Callable[..., object]: ...


class Runtime:
    """Create and discover ordinary Contexts through explicit Control authority."""

    def __init__(
        self,
        *,
        context: CompositionRuntimeContext,
        config: Mapping[str, object],
        control: ControlApi,
        create_request: ControlApi,
        list_request: ControlApi,
        credentials_request: ControlApi,
        knot: ControlApi,
    ) -> None:
        self.context = context
        self.config = config
        self.control = control
        self.create_request = create_request
        self.list_request = list_request
        self.credentials_request = credentials_request
        self.knot = knot

    def execute(self, value: object) -> dict[str, object]:
        result = self.knot.require("execute")(value)
        if not isinstance(result, dict):
            raise TypeError("Norn Knot must return a result mapping")
        return result

    def handle_create(self, value: object) -> object:
        request = self.create_request.require("execute")(value)
        if not isinstance(request, Mapping):
            raise TypeError("request strand must return a mapping")
        configured = self.set_config(request["config"])
        if type(configured) is not bool:
            raise TypeError("Context config set must return a boolean")
        return self.create(context_id=request["context_id"], name=request["name"])

    def handle_list(self, value: object) -> object:
        request = self.list_request.require("execute")(value)
        if not isinstance(request, Mapping):
            raise TypeError("request strand must return a mapping")
        configured = self.set_config(request["config"])
        if type(configured) is not bool:
            raise TypeError("Context config set must return a boolean")
        return self.list()

    def handle_credentials(self, value: object) -> object:
        request = self.credentials_request.require("execute")(value)
        if not isinstance(request, Mapping):
            raise TypeError("request strand must return a mapping")
        configured = self.set_config(request["config"])
        if type(configured) is not bool:
            raise TypeError("Context config set must return a boolean")
        return self.credentials(context_id=request["context_id"])

    def set_config(self, values: Mapping[str, object]) -> bool:
        result = self.control.require("set")(values)
        if type(result) is not bool:
            raise TypeError("control config set must return a boolean")
        return result

    def list(self) -> list[dict[str, object]]:
        values = self._values()
        credentials = self.control.require("credentials")()
        result = _control_client(
            _state_string(credentials["control_locator"], "control_locator"),
            _state_string(credentials["control_token"], "control_token"),
            self._environment(),
            self._timeout(values),
        ).contexts()
        return [dict(item) for item in result]

    def create(self, context_id: str, name: str = "") -> dict[str, object]:
        """Create one Context and its registry instance and credential socket."""
        values = self._values()
        environment = self._environment()
        credentials = self.control.require("credentials")()
        control_locator = _state_string(credentials["control_locator"], "control_locator")
        control_token = _state_string(credentials["control_token"], "control_token")
        dix_owner = _state_string(credentials["owner_token"], "owner_token")
        registry_owner = _context_owner_from_id(
            CONTROL_CONTEXT_ID,
            dix_owner,
            control_locator,
            environment,
            self._timeout(values),
        )
        # Check registry collisions before creating any owned external resource.
        for query in (
            lambda: registry_owner.instance_snapshot(instance_id=context_id),
            lambda: registry_owner.socket_info(socket_id=context_id),
        ):
            try:
                query()
            except ResourceNotFound:
                continue
            raise ValueError("context registry already exists")
        context = create_context(
            context_id=context_id,
            name=name or context_id,
            control=control_locator,
            control_token=control_token,
            timeout=self._timeout(values),
            env=environment,
        )
        instance_attempted = False
        socket_attempted = False
        try:
            instance_attempted = True
            registry_owner.instance_create(
                instance_id=context_id,
                name=context_id,
                state={
                    "context_locator": str(context.direct_locator),
                    "owner_token": context.owner_token,
                },
            )
            socket_attempted = True
            socket_record = registry_owner.socket_create(
                socket_id=context_id,
                name=context_id,
                read=[f"instance:{context_id}"],
            )
        # Context creation spans several external calls and therefore owns broad rollback.
        except Exception as error:  # noqa: BLE001
            cleanup_errors: list[str] = []
            if socket_attempted:
                try:
                    registry_owner.socket_delete(socket_id=context_id)
                except ResourceNotFound:
                    pass
                except Exception as cleanup_error:  # noqa: BLE001
                    cleanup_errors.append(f"credential socket cleanup: {type(cleanup_error).__name__}")
            if instance_attempted:
                try:
                    registry_owner.instance_delete(instance_id=context_id)
                except ResourceNotFound:
                    pass
                except Exception as cleanup_error:  # noqa: BLE001
                    cleanup_errors.append(
                        f"registry instance cleanup: {type(cleanup_error).__name__}"
                    )
            try:
                _control_client(
                    control_locator,
                    control_token,
                    environment,
                    self._timeout(values),
                ).context_delete(context_id=context_id)
            except Exception as cleanup_error:  # noqa: BLE001
                cleanup_errors.append(f"target context cleanup: {type(cleanup_error).__name__}")
            _raise_with_cleanup(error, cleanup_errors)
        assert socket_record is not None
        return {
            "context_id": context.context_id,
            "context_locator": str(context.direct_locator),
            "owner_token": context.owner_token,
            "credential_socket": str(socket_record["socket"]),
            "credential_socket_id": context_id,
        }

    def native_list(
        self,
        *,
        control_locator: str,
        control_token: str,
        environment: Mapping[str, str] | None = None,
        timeout: float = 5.0,
    ) -> list[dict[str, object]]:
        """List native Context topology through only the supplied Control access."""
        result = self._native_control(
            control_locator=control_locator,
            control_token=control_token,
            environment=environment,
            timeout=timeout,
        ).contexts()
        return sorted((dict(item) for item in result), key=lambda item: item["id"])

    def native_create(
        self,
        *,
        control_locator: str,
        control_token: str,
        context_id: str,
        name: str = "",
        environment: Mapping[str, str] | None = None,
        timeout: float = 5.0,
    ) -> dict[str, object]:
        """Create one native Context without touching the DIX control registry."""
        return dict(
            self._native_control(
                control_locator=control_locator,
                control_token=control_token,
                environment=environment,
                timeout=timeout,
            ).context_create(context_id=context_id, name=name or None)
        )

    def native_delete(
        self,
        *,
        control_locator: str,
        control_token: str,
        context_id: str,
        environment: Mapping[str, str] | None = None,
        timeout: float = 5.0,
    ) -> dict[str, object]:
        """Delete one native Context without touching the DIX control registry."""
        return dict(
            self._native_control(
                control_locator=control_locator,
                control_token=control_token,
                environment=environment,
                timeout=timeout,
            ).context_delete(context_id=context_id)
        )

    def credentials(self, context_id: str) -> dict[str, object]:
        """Read one Context credential through its scoped credential socket."""
        values = self._values()
        environment = self._environment()
        credential_socket = _credential_socket_client(
            self._daemon_id(values),
            context_id,
            environment,
            self._timeout(values),
        )
        return {
            "context_locator": _state_string(credential_socket.get("context_locator"), "context_locator"),
            "owner_token": _state_string(credential_socket.get("owner_token"), "owner_token"),
        }

    @staticmethod
    def _native_control(
        *,
        control_locator: str,
        control_token: str,
        environment: Mapping[str, str] | None,
        timeout: float,
    ):
        locator = _required_string(control_locator, "control_locator")
        token = _required_string(control_token, "control_token")
        if environment is not None and (
            not isinstance(environment, Mapping)
            or any(
                not isinstance(key, str) or not isinstance(value, str)
                for key, value in environment.items()
            )
        ):
            raise TypeError("environment must be a string mapping")
        return RobaClient(
            env={} if environment is None else dict(environment),
            timeout=validate_timeout(timeout),
        ).control(locator=locator, token=token)

    def _values(self) -> Mapping[str, object]:
        values = self.control.require("get")()
        if not isinstance(values, Mapping):
            raise TypeError("ROBA daemon config must return a mapping")
        return values

    def _environment(self) -> Mapping[str, str]:
        environment = self.control.require("environment")()
        if not isinstance(environment, Mapping):
            raise TypeError("ROBA config environment must return a mapping")
        return {key: value for key, value in environment.items()
                if isinstance(key, str) and isinstance(value, str)}

    def _daemon_id(self, values: Mapping[str, object]) -> str:
        return _required_string(values.get("daemon_id"), "daemon_id")

    def _timeout(self, values: Mapping[str, object]) -> float:
        value = values.get("timeout")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError("ROBA config timeout must be a number")
        return float(value)


def _context_owner_from_id(
    context_id: str,
    token: str,
    control_locator: str,
    environment: Mapping[str, str],
    timeout: float,
) -> ContextApi:
    return RobaClient(env=environment, timeout=timeout).context(
        locator=f"id:{context_id}",
        control=control_locator,
        token=token,
    )


def _control_client(
    locator: str,
    token: str,
    environment: Mapping[str, str],
    timeout: float,
) -> ControlApi:
    return RobaClient(env=environment, timeout=timeout).control(
        locator=locator,
        token=token,
    )


def _credential_socket_client(
    daemon_id: str,
    context_id: str,
    environment: Mapping[str, str],
    timeout: float,
) -> ContextApi:
    socket = principal_socket(
        daemon_id,
        CONTROL_CONTEXT_ID,
        context_id,
        environment,
    )
    return RobaClient(env=environment, timeout=timeout).context(
        locator=f"unix:{socket}",
        scope=f"id:{context_id}",
        token=None,
    )


def _state_string(value: object, name: str) -> str:
    return _required_string(value, name)


def _required_string(value: object, name: str) -> str:
    if not isinstance(value, str) or not value:
        raise TypeError(f"{name} must be a non-empty string")
    return value


def _raise_with_cleanup(error: Exception, cleanup_errors: list[str]) -> None:
    if cleanup_errors:
        raise ContextCleanupError(error, cleanup_errors) from None
    raise error
