from __future__ import annotations

import json

import pytest
from roba import ResourceNotFound, TransportError

pytest_plugins = ["roba_manager_support"]


def test_real_manager_access_rights_rebind_and_independent_consumers(real_manager):
    r = real_manager
    call = r.manager.require
    a = call("create")("ma")
    b = call("create")("mb")
    owner = r.control.require("create_context")("data")
    data = r.client.context(locator=owner["context_locator"], token=owner["owner_token"])
    data.set("first", "initial")
    data.set("other", "untouched")
    one = call("assign")("ma", "data", "token", ["read"])
    two = call("assign")("mb", "data", "token", ["write"])
    access_one = r.access.require("from_manager")(a["manager_socket"], one["assignment_id"])
    access_two = r.access.require("from_manager")(b["manager_socket"], two["assignment_id"])
    assert access_one["token"] != access_two["token"]
    reader = r.client.context(locator=access_one["context_locator"], token=access_one["token"])
    writer = r.client.context(locator=access_two["context_locator"], token=access_two["token"])
    assert reader.get("first") == "initial"
    with pytest.raises(TransportError):
        reader.set("first", "denied")
    writer.set("first", "updated")
    assert writer.get("first") == "updated"
    assert data.get("other") == "untouched"
    assert two["access"] == {"context": ["read", "write"]}
    public = json.dumps([call("list")(), call("get")(one["assignment_id"])])
    assert all(
        secret not in public
        for secret in (access_one["token"], access_two["token"], owner["owner_token"])
    )
    socket = r.client.context(locator=a["manager_socket"], token=None)
    with pytest.raises(TransportError):
        socket.set("bad", {})
    with pytest.raises(ResourceNotFound):
        socket.get(two["assignment_id"])
    with pytest.raises(TransportError):
        r.client.context(locator=owner["context_locator"], token=None).get("first")
    with pytest.raises(ValueError, match="active assignment"):
        call("assign")("ma", "data", "token", ["read"])
    token_count = len(data.tokens())
    r.controller.context_delete(context_id="ma")
    call("create")("mc")
    context_count = len(r.controller.contexts())
    rebound = call("rebind")(one["assignment_id"], "mc")
    assert rebound["token_id"] == one["token_id"]
    assert call("credentials")(one["assignment_id"]) == access_one
    assert len(data.tokens()) == token_count
    assert len(r.controller.contexts()) == context_count
    assert reader.get("first") == writer.get("first") == "updated"
    assert call("detach")(one["assignment_id"])["attached"] is False
    assert call("get")(one["assignment_id"])["attached"] is False
    assert reader.get("first") == "updated"
    assert call("rebind")(one["assignment_id"], "mc")["attached"] is True
    assert len(data.tokens()) == token_count


def test_owner_and_context_manage_grant_are_not_data_inheritance(real_manager):
    r = real_manager
    m = r.manager.require
    for name in ("own", "mg", "gr"):
        m("create")(name)
    entry = m("create_context")("own", "target")
    owner = r.client.context(**_kwargs(m("credentials")(entry["assignment_id"])))
    assert entry["token_id"] == "owner"
    assert len(owner.tokens()) == 1
    manager_entry = m("assign")("mg", "target", "token", ["manage"])
    grant_entry = m("assign")("gr", "target", "token", ["grant"])
    manager = r.client.context(**_kwargs(m("credentials")(manager_entry["assignment_id"])))
    grant = r.client.context(**_kwargs(m("credentials")(grant_entry["assignment_id"])))
    manager.instance_create(instance_id="i")
    with pytest.raises(TransportError):
        manager.with_scope("id:i").set("value", 1)
    grant.token_create(token_id="delegated", read=["context"])
    with pytest.raises(TransportError):
        grant.set("value", 1)
    before = len(owner.tokens())
    with pytest.raises(ValueError):
        m("assign")("mg", "target", "owner", ["read"])
    assert len(owner.tokens()) == before


def _kwargs(access):
    return {"locator": access["context_locator"], "token": access["token"]}


@pytest.mark.parametrize("method", ["instance_create", "socket_create"])
@pytest.mark.parametrize("after", [False, True])
def test_control_registration_write_failures_clean_new_context_only(
    real_manager, monkeypatch, method, after
):
    from roba import ContextApi

    r = real_manager
    r.control.require("create_context")("keep")
    original = getattr(ContextApi, method)
    fired = False

    def fault(self, **kwargs):
        nonlocal fired
        relevant = kwargs.get("instance_id", kwargs.get("socket_id")) == "broken"
        if relevant and not fired:
            fired = True
            if after:
                original(self, **kwargs)
            raise RuntimeError("injected")
        return original(self, **kwargs)

    monkeypatch.setattr(ContextApi, method, fault)
    with pytest.raises(RuntimeError):
        r.control.require("create_context")("broken")
    assert fired
    with pytest.raises(ResourceNotFound):
        r.controller.context_info(context_id="broken")
    r.controller.context_info(context_id="keep")
    # The failed registry allocation does not reserve the name permanently.
    r.control.require("create_context")("broken")


@pytest.mark.parametrize("stage", ["socket_create", "metadata", "projection"])
@pytest.mark.parametrize("after", [False, True])
def test_manager_creation_and_assigned_context_failures(real_manager, monkeypatch, stage, after):
    from roba import ContextApi

    r = real_manager
    call = r.manager.require
    method = "socket_create" if stage == "socket_create" else "set"
    original = getattr(ContextApi, method)
    if stage == "projection":
        call("create")("keep")
    fired = False

    def fault(self, *args, **kwargs):
        nonlocal fired
        relevant = (
            (method == "socket_create" and kwargs.get("socket_id") == "credentials")
            or (stage == "metadata" and args and args[0] == "manager:broken")
            or (
                stage == "projection"
                and args
                and str(args[0]).startswith("a")
                and not str(args[0]).startswith("assignment:")
            )
        )
        if relevant and not fired:
            fired = True
            if after:
                original(self, *args, **kwargs)
            raise RuntimeError("injected secret-marker")
        return original(self, *args, **kwargs)

    monkeypatch.setattr(ContextApi, method, fault)
    with pytest.raises(RuntimeError) as caught:
        if stage == "projection":
            call("create_context")("keep", "broken", access_kind="token", capabilities=["read"])
        else:
            call("create")("broken")
    assert fired
    assert "secret-marker" not in str(caught.value)
    with pytest.raises(ResourceNotFound):
        r.controller.context_info(context_id="broken")
    if stage == "projection":
        r.controller.context_info(context_id="keep")
    assert call("list")() == []


def test_context_registry_namespace_and_assignment_ids_do_not_collide(real_manager):
    r = real_manager
    m = r.manager.require
    m("create")("m1")
    record = m("create_context")("m1", "data")
    # Context ID equal to an assignment ID lives in the Instance namespace.
    r.control.require("create_context")(record["assignment_id"])
    assert m("get")(record["assignment_id"])["context_id"] == "data"
    assert r.control.require("context_credentials")(record["assignment_id"])


def test_real_state_with_token_ignores_ambient_scope_and_never_falls_back(
    real_manager, monkeypatch
):
    from dix.core.composition import CompositionInstanceSpec

    r = real_manager
    r.manager.require("create")("m1")
    entry = r.manager.require("create_context")(
        "m1", "data", access_kind="token", capabilities=["read"]
    )
    access = r.manager.require("credentials")(entry["assignment_id"])
    owner = r.control.require("context_credentials")("data")
    remote = r.client.context(locator=owner["context_locator"], token=owner["owner_token"])
    remote.set("value", "first")
    (r.root / "state.toml").write_text('name = "Data"\n[fields.value]\ntype = "string"\n')
    monkeypatch.setenv("ROBA_SCOPE", "id:wrong")
    state = r.compositions.create_instance(
        CompositionInstanceSpec(
            "consumer", "dix/roba/state", {"model": "state.toml", "access": access}, r.root
        ),
        owner_scope_id="consumer",
    )
    try:
        assert state.api.require("get")() == {"value": "first"}
        with pytest.raises(TransportError):
            state.api.require("set")({"value": "denied"})
        assert remote.get("value") == "first"
        remote.token_access(token_id=entry["token_id"], write=["context"])
        assert state.api.require("set")({"value": "allowed"}) is True
        r.controller.context_delete(context_id="m1")
        assert state.api.require("get")() == {"value": "allowed"}
    finally:
        r.compositions.destroy_instance("consumer", "consumer")


def test_real_assign_write_failpoints_and_rebind_detach_compensation(real_manager, monkeypatch):
    from roba import ContextApi

    r = real_manager
    m = r.manager.require
    m("create")("old")
    m("create")("new")
    created = r.control.require("create_context")("data")
    data = r.client.context(locator=created["context_locator"], token=created["owner_token"])
    for method, key_prefix, path_fragment in (
        ("token_create", "", "/contexts/data/"),
        ("set", "assignment:", ""),
        ("set", "a", "/contexts/old/"),
    ):
        for after in (False, True):
            original = getattr(ContextApi, method)
            fired = False

            def fault(
                self,
                *args,
                _path=path_fragment,
                _prefix=key_prefix,
                _after=after,
                _original=original,
                **kw,
            ):
                nonlocal fired
                match = _path in str(self.transport.socket)
                if args:
                    match = match and str(args[0]).startswith(_prefix)
                if match and not fired:
                    fired = True
                    if _after:
                        _original(self, *args, **kw)
                    raise RuntimeError("injected")
                return _original(self, *args, **kw)

            with monkeypatch.context() as patch:
                patch.setattr(ContextApi, method, fault)
                with pytest.raises(RuntimeError):
                    m("assign")("old", "data", "token", ["read"])
            assert fired
            assert len(data.tokens()) == 1
            assert m("list")() == []
    record = m("assign")("old", "data", "token", ["write"])
    original_record = m("get")(record["assignment_id"])
    token = m("credentials")(record["assignment_id"])
    for operation, method, key_prefix, path_fragment in (
        ("rebind", "set", "a", "/contexts/new/"),
        ("rebind", "delete", "a", "/contexts/old/"),
        ("rebind", "set", "assignment:", ""),
        ("detach", "delete", "a", "/contexts/old/"),
        ("detach", "set", "assignment:", ""),
    ):
        for after in (False, True):
            original = getattr(ContextApi, method)
            fired = False

            def fault(
                self,
                key,
                *args,
                _path=path_fragment,
                _prefix=key_prefix,
                _after=after,
                _original=original,
                **kw,
            ):
                nonlocal fired
                if _path in str(self.transport.socket) and key.startswith(_prefix) and not fired:
                    fired = True
                    if _after:
                        _original(self, key, *args, **kw)
                    raise RuntimeError("injected")
                return _original(self, key, *args, **kw)

            with monkeypatch.context() as patch:
                patch.setattr(ContextApi, method, fault)
                with pytest.raises(RuntimeError):
                    if operation == "rebind":
                        m(operation)(record["assignment_id"], "new")
                    else:
                        m(operation)(record["assignment_id"])
            assert fired
            assert m("get")(record["assignment_id"]) == original_record
            assert m("credentials")(record["assignment_id"]) == token
            assert len(data.tokens()) == 2


@pytest.mark.parametrize("after", [False, True])
def test_initial_allocation_failure_does_not_guess_ownership(real_manager, monkeypatch, after):
    from roba.transport import TransportClient

    r = real_manager
    r.control.require("create_context")("foreign")
    original = TransportClient.request

    def fault(self, method, path, **kwargs):
        if (
            method == "POST"
            and path == "/contexts"
            and kwargs.get("json_body", {}).get("id") == "lost"
        ):
            if after:
                original(self, method, path, **kwargs)
            raise RuntimeError("lost allocation response")
        return original(self, method, path, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(TransportClient, "request", fault)
        with pytest.raises(RuntimeError):
            r.manager.require("create")("lost")
    r.controller.context_info(context_id="foreign")
    if after:
        # No returned Owner credential: a live ID is not proof of ownership.
        r.controller.context_info(context_id="lost")
        r.controller.context_delete(context_id="lost")
    else:
        with pytest.raises(ResourceNotFound):
            r.controller.context_info(context_id="lost")
    assert r.manager.require("list")() == []


@pytest.mark.parametrize("stage", ["control", "manager", "token"])
def test_real_secondary_cleanup_failure_preserves_primary_and_safe_steps(
    real_manager, monkeypatch, stage
):
    from roba import ContextApi, ControlApi

    r = real_manager
    m = r.manager.require
    m("create")("keep")
    r.control.require("create_context")("data")
    socket_create = ContextApi.socket_create
    context_delete = ControlApi.context_delete
    token_delete = ContextApi.token_delete
    state_set = ContextApi.set

    def socket_failure(self, **kwargs):
        key = "broken" if stage == "control" else "credentials"
        if kwargs.get("socket_id") == key:
            raise RuntimeError("primary-secret")
        return socket_create(self, **kwargs)

    def projection_failure(self, key, value):
        if "/contexts/keep/" in str(self.transport.socket):
            raise RuntimeError("primary-secret")
        return state_set(self, key, value)

    def context_cleanup_failure(self, **kwargs):
        if kwargs.get("context_id") == "broken":
            raise RuntimeError("cleanup-secret")
        return context_delete(self, **kwargs)

    def token_cleanup_failure(self, **kwargs):
        if kwargs.get("token_id") != "owner":
            raise RuntimeError("cleanup-secret")
        return token_delete(self, **kwargs)

    with monkeypatch.context() as patch:
        if stage == "token":
            patch.setattr(ContextApi, "set", projection_failure)
            patch.setattr(ContextApi, "token_delete", token_cleanup_failure)
        else:
            patch.setattr(ContextApi, "socket_create", socket_failure)
            patch.setattr(ControlApi, "context_delete", context_cleanup_failure)
        with pytest.raises(RuntimeError) as caught:
            if stage == "token":
                m("assign")("keep", "data", "token", ["read"])
            else:
                m("create")("broken")
    error = caught.value
    assert error.primary.args == ("primary-secret",)
    assert error.cleanup_failures
    assert ("token" if stage == "token" else "target context") in str(error)
    assert "primary-secret" not in str(error) and "cleanup-secret" not in str(error)
    r.controller.context_info(context_id="keep")
    r.controller.context_info(context_id="data")
    if stage != "token":
        r.controller.context_info(context_id="broken")
        r.controller.context_delete(context_id="broken")
    else:
        access = r.control.require("context_credentials")("data")
        owner = r.client.context(locator=access["context_locator"], token=access["owner_token"])
        for token in owner.tokens():
            if token["id"] != "owner":
                owner.token_delete(token_id=token["id"])
    assert m("list")() == []
