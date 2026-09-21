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
