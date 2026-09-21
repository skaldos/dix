from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from contextlib import contextmanager
from copy import deepcopy
from typing import Protocol
from uuid import uuid4

from roba import ResourceNotFound, RobaClient
from roba.identifiers import validate_identifier

from dix.core.composition import CompositionRuntimeContext

# State keys and registry Instances occupy distinct ROBA namespaces.
_ASSIGNMENT = "assignment:"
_MANAGER = "manager:"
_SOCKET = "credentials"


class Api(Protocol):
    def require(self, function_id: str) -> Callable[..., object]: ...


class ManagementError(RuntimeError):
    """A failed operation with secret-free diagnostics and explicit cleanup evidence."""

    def __init__(self, operation: str, primary: Exception, cleanup: list[str]) -> None:
        # Control and Manager runtimes share these exception attributes without
        # importing each other's dynamically loaded runtime modules.
        nested = getattr(primary, "cleanup_failures", ())
        cleanup = [*nested, *cleanup]
        primary = getattr(primary, "primary", primary)
        self.primary = primary
        self.cleanup_failures = tuple(cleanup)
        message = f"{operation} failed ({type(primary).__name__})"
        if cleanup:
            message += "; cleanup incomplete: " + ", ".join(cleanup)
        super().__init__(message)


@contextmanager
def _changes(operation: str):
    """Compensate attempted writes; no atomicity, crash recovery or concurrency claim."""
    undo: list[tuple[str, Callable[[], object]]] = []
    try:
        yield undo
    except Exception as error:  # noqa: BLE001
        cleanup = []
        for label, action in reversed(undo):
            try:
                action()
            except Exception as cleanup_error:  # noqa: BLE001
                nested = getattr(cleanup_error, "cleanup_failures", ())
                if nested:
                    cleanup.extend(f"{label}: {step}" for step in nested)
                else:
                    cleanup.append(f"{label} ({type(cleanup_error).__name__})")
        raise ManagementError(operation, error, cleanup) from None


def _absent_ok(action: Callable[[], object]) -> None:
    try:
        action()
    except ResourceNotFound:
        pass


def _id(value: object, label: str) -> str:
    try:
        if not isinstance(value, str):
            raise TypeError
        return validate_identifier(value, label=label)
    except (TypeError, ValueError):
        raise ValueError(f"invalid {label}") from None


def _rights(kind: str, capabilities: object) -> dict[str, list[str]]:
    if kind not in ("owner", "token"):
        raise ValueError("access_kind must be owner or token")
    if not isinstance(capabilities, (list, tuple)):
        raise TypeError("capabilities must be a list or tuple")
    if any(
        not isinstance(c, str) or c not in {"read", "write", "manage", "grant"}
        for c in capabilities
    ):
        raise ValueError("invalid Context capability")
    if (kind == "owner" and capabilities) or (kind == "token" and not capabilities):
        raise ValueError("owner requires no capabilities; token requires capabilities")
    normalized = set(capabilities)
    if "write" in normalized:
        normalized.add("read")
    return {"context": sorted(normalized)} if normalized else {}


def _public(record: Mapping[str, object]) -> dict[str, object]:
    # Allowlist: adding an internal secret field cannot leak through list/get.
    return deepcopy(
        {
            key: record[key]
            for key in (
                "assignment_id",
                "manager_id",
                "context_id",
                "context_locator",
                "access_kind",
                "token_id",
                "access",
                "attached",
            )
        }
    )


class Runtime:
    """Optional credential managers over the existing central DIX control registry."""

    def __init__(
        self,
        *,
        context: CompositionRuntimeContext,
        config: Mapping[str, object],
        control: Api,
        context_access: Api,
    ) -> None:
        self.control = control
        self.context_access = context_access

    def get_config(self) -> dict[str, object]:
        return self.control.require("get")()

    def set_config(self, values: Mapping[str, object]) -> bool:
        return self.control.require("set")(values)

    def _client(self):
        config = self.get_config()
        return RobaClient(
            env={
                "ROBA_RUNTIME_ROOT": str(config["runtime_root"]),
                "ROBA_LOGS_ROOT": str(config["logs_root"]),
            },
            timeout=float(config["timeout"]),
        )

    def _registry(self):
        credentials = self.control.require("control_credentials")()
        return self._client().context(
            locator="id:dix.control",
            control=credentials["control_locator"],
            token=credentials["owner_token"],
        )

    def _controller(self):
        credentials = self.control.require("control_credentials")()
        return self._client().control(
            locator=credentials["control_locator"], token=credentials["control_token"]
        )

    def _owner(self, context_id: str):
        credentials = self.control.require("context_credentials")(context_id)
        return self._client().context(
            locator=credentials["context_locator"], token=credentials["owner_token"]
        )

    def _manager(self, manager_id: str):
        metadata = self._registry().get(_MANAGER + manager_id)
        # Query the authority so a genuinely deleted context is distinguishable from
        # unreachable sockets, access failures or stale local paths.
        self._controller().context_info(context_id=manager_id)
        owner = self._owner(manager_id)
        owner.socket_info(socket_id=_SOCKET)
        return owner, metadata

    def _discard_created_context(self, context_id: str) -> None:
        # All actions are attempted, even when one cleanup fails.
        failures = []
        primary = None
        actions = [
            ("target context", lambda: self._controller().context_delete(context_id=context_id)),
            ("registry socket", lambda: self._registry().socket_delete(socket_id=context_id)),
            ("registry instance", lambda: self._registry().instance_delete(instance_id=context_id)),
        ]
        for label, action in actions:
            try:
                _absent_ok(action)
            except Exception as error:  # noqa: BLE001
                primary = primary or error
                failures.append(f"{label} ({type(error).__name__})")
        if failures:
            assert primary is not None
            raise ManagementError(f"cleanup Context {context_id}", primary, failures) from None

    def create(self, manager_id: str, name: str = "") -> dict[str, object]:
        manager_id = _id(manager_id, "manager id")
        if not isinstance(name, str):
            raise TypeError("name must be a string")
        registry = self._registry()
        if registry.get(_MANAGER + manager_id, None) is not None:
            raise ValueError("manager already registered")
        with _changes(f"create manager {manager_id}") as undo:
            created = self.control.require("create_context")(manager_id, name)
            undo.append(
                (f"context {manager_id}", lambda: self._discard_created_context(manager_id))
            )
            owner = self._owner(manager_id)
            socket = owner.socket_create(socket_id=_SOCKET, read=["context"])
            metadata = {
                "manager_id": manager_id,
                "context_locator": created["context_locator"],
                "manager_socket": f"unix:{socket['socket']}",
            }
            undo.append(
                (
                    "manager registry",
                    lambda: _absent_ok(lambda: registry.delete(_MANAGER + manager_id)),
                )
            )
            registry.set(_MANAGER + manager_id, metadata)
        return metadata

    def _collision(self, manager_id: str, context_id: str, excluding: str = "") -> None:
        if any(
            r["context_id"] == context_id and r["attached"] and r["assignment_id"] != excluding
            for r in self.list(manager_id)
        ):
            raise ValueError("manager already has an active assignment for this Context")

    def assign(
        self,
        manager_id: str,
        context_id: str,
        access_kind: str = "owner",
        capabilities: Sequence[str] = (),
    ) -> dict[str, object]:
        manager_id = _id(manager_id, "manager id")
        context_id = _id(context_id, "context id")
        rights = _rights(access_kind, capabilities)
        manager, _ = self._manager(manager_id)
        self._collision(manager_id, context_id)
        owner = self._owner(context_id)
        owner.connect()  # Fail before token creation/registry writes on stale owner access.
        registry = self._registry()
        assignment_id = "a" + uuid4().hex
        token_id = assignment_id if access_kind == "token" else "owner"
        if registry.get(_ASSIGNMENT + assignment_id, None) is not None:
            raise ValueError("assignment id collision")
        if manager.get(assignment_id, None) is not None:
            raise ValueError("manager projection collision")
        # No speculative deletion of a preexisting token on ID collision.
        if access_kind == "token" and any(t["id"] == token_id for t in owner.tokens()):
            raise ValueError("token id collision")
        with _changes(f"assign {assignment_id}") as undo:
            if access_kind == "token":
                undo.append(
                    (
                        f"token {token_id}",
                        lambda: _absent_ok(lambda: owner.token_delete(token_id=token_id)),
                    )
                )
                issued = owner.token_create(
                    token_id=token_id, **{c: ["context"] for c in rights["context"]}
                )
                token = issued["token"]
            else:
                token = self.control.require("context_credentials")(context_id)["owner_token"]
            access = self.context_access.require("resolve")(
                {"context_locator": str(owner.locator), "token": token}
            )
            record = {
                "assignment_id": assignment_id,
                "manager_id": manager_id,
                "context_id": context_id,
                **access,
                "access_kind": access_kind,
                "token_id": token_id,
                "access": rights,
                "attached": True,
            }
            undo.append(
                (
                    "assignment registry",
                    lambda: _absent_ok(lambda: registry.delete(_ASSIGNMENT + assignment_id)),
                )
            )
            registry.set(_ASSIGNMENT + assignment_id, record)
            undo.append(
                ("manager projection", lambda: _absent_ok(lambda: manager.delete(assignment_id)))
            )
            manager.set(assignment_id, access)
        return _public(record)

    def create_context(
        self,
        manager_id: str,
        context_id: str,
        name: str = "",
        access_kind: str = "owner",
        capabilities: Sequence[str] = (),
    ):
        manager_id = _id(manager_id, "manager id")
        context_id = _id(context_id, "context id")
        if not isinstance(name, str):
            raise TypeError("name must be a string")
        _rights(access_kind, capabilities)
        self._manager(manager_id)
        self._collision(manager_id, context_id)
        with _changes(f"create assigned Context {context_id}") as undo:
            self.control.require("create_context")(context_id, name)
            undo.append(
                (f"context {context_id}", lambda: self._discard_created_context(context_id))
            )
            return self.assign(manager_id, context_id, access_kind, capabilities)

    def list(self, manager_id: str = "") -> list[dict[str, object]]:
        if manager_id:
            _id(manager_id, "manager id")
        records = self._registry().state()
        return sorted(
            (
                _public(v)
                for k, v in records.items()
                if k.startswith(_ASSIGNMENT) and (not manager_id or v["manager_id"] == manager_id)
            ),
            key=lambda r: r["assignment_id"],
        )

    def _record(self, assignment_id: str) -> dict[str, object]:
        _id(assignment_id, "assignment id")
        return deepcopy(self._registry().get(_ASSIGNMENT + assignment_id))

    def get(self, assignment_id: str) -> dict[str, object]:
        return _public(self._record(assignment_id))

    def credentials(self, assignment_id: str) -> dict[str, str]:
        record = self._record(assignment_id)
        return self.context_access.require("resolve")(
            {"context_locator": record["context_locator"], "token": record["token"]}
        )

    def _old_projection(self, record):
        if not record["attached"]:
            return None, None
        try:
            self._controller().context_info(context_id=record["manager_id"])
        except ResourceNotFound:
            return None, None
        # Only authority-confirmed absence is tolerated. A stale registry or denied
        # owner socket must not be silently interpreted as deletion.
        owner, _ = self._manager(record["manager_id"])
        return owner, owner.get(record["assignment_id"], None)

    def rebind(self, assignment_id: str, manager_id: str) -> dict[str, object]:
        _id(manager_id, "manager id")
        record = self._record(assignment_id)
        manager, _ = self._manager(manager_id)
        self._collision(manager_id, record["context_id"], excluding=assignment_id)
        old, old_value = self._old_projection(record)
        access = self.credentials(assignment_id)
        new_value = manager.get(assignment_id, None)
        if new_value is not None and new_value != access:
            raise ValueError("manager projection collision")
        if record["manager_id"] == manager_id and record["attached"] and new_value == access:
            return _public(record)
        registry = self._registry()
        updated = {**record, "manager_id": manager_id, "attached": True}
        with _changes(f"rebind {assignment_id}") as undo:
            undo.append(
                ("new manager projection", lambda: _restore(manager, assignment_id, new_value))
            )
            manager.set(assignment_id, access)
            if old is not None and old_value is not None and record["manager_id"] != manager_id:
                undo.append(("old manager projection", lambda: old.set(assignment_id, old_value)))
                old.delete(assignment_id)
            undo.append(
                ("assignment registry", lambda: registry.set(_ASSIGNMENT + assignment_id, record))
            )
            registry.set(_ASSIGNMENT + assignment_id, updated)
        return _public(updated)

    def detach(self, assignment_id: str) -> dict[str, object]:
        record = self._record(assignment_id)
        if not record["attached"]:
            return _public(record)
        old, old_value = self._old_projection(record)
        registry = self._registry()
        updated = {**record, "attached": False}
        with _changes(f"detach {assignment_id}") as undo:
            if old is not None and old_value is not None:
                undo.append(("manager projection", lambda: old.set(assignment_id, old_value)))
                old.delete(assignment_id)
            undo.append(
                ("assignment registry", lambda: registry.set(_ASSIGNMENT + assignment_id, record))
            )
            registry.set(_ASSIGNMENT + assignment_id, updated)
        return _public(updated)


def _restore(remote, key, value):
    if value is None:
        _absent_ok(lambda: remote.delete(key))
    else:
        remote.set(key, value)
