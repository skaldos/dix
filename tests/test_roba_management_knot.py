from __future__ import annotations

import json

import pytest
from roba import ResourceNotFound

from dix.core import ModuleComponent
from dix.core.composition import CompositionInstanceSpec

pytest_plugins = ["roba_manager_support"]


def management(r):
    instance = r.compositions.create_instance(
        CompositionInstanceSpec("management", "dix/roba/management", {}, r.root),
        owner_scope_id="test",
    )
    instance.api.require("set_config")(r.config)
    return instance.api


def test_real_knot_executes_in_order_and_keeps_direct_handlers(real_manager):
    r = real_manager
    api = management(r)
    assert api.require("execute")({"unknown": 1}) == {}
    result = api.require("execute")(
        {
            "create": {"manager_id": "norn"},
            "create_context": {
                "manager_id": "norn",
                "context_id": "data",
                "access_kind": "token",
                "capabilities": ["write"],
            },
        }
    )
    entry = result["create_context"]
    assert entry["access"] == {"context": ["read", "write"]}
    assert r.manager.require("get")(entry["assignment_id"]) == entry
    assert api.require("detach")({"assignment_id": entry["assignment_id"]})["attached"] is False
    with pytest.raises(ValueError):
        api.require("create")({"manager_id": "bad", "dispatch": "arbitrary"})
    with pytest.raises(ResourceNotFound):
        r.controller.context_info(context_id="bad")
    with pytest.raises(ValueError):
        api.require("execute")(
            {
                "create": {"manager_id": "survives"},
                "assign": {
                    "manager_id": "survives",
                    "context_id": "data",
                    "access_kind": "token",
                    "capabilities": ["owner"],
                },
            }
        )
    r.controller.context_info(context_id="survives")  # No multi-field transaction.
    r.compositions.destroy_instance("test", "management")


def test_knot_binds_only_immediate_owner_and_allows_a_local_variant(real_manager):
    r = real_manager
    root = r.root / "variant"
    folder = root / "compositions" / "local"
    folder.mkdir(parents=True)
    (folder / "composition.toml").write_text("""[composition]
id = "local"
[compositions.knot]
use = "dix/norn/knot"
config = { model = "knot.toml" }
[compositions.request]
use = "dix/roba/manager_request"
config = { operation = "create" }
[functions.create]
[functions.execute]
""")
    (folder / "knot.toml").write_text("""[knot]
id = "local"
[fields.create]
strand = "request"
handler = "create"
""")
    (folder / "runtime.py").write_text("""class Runtime:
    def __init__(self, *, context, config, knot, request):
        self.knot, self.request, self.tag = knot, request, config["tag"]
    def execute(self, value):
        return self.knot.require("execute")(value)
    def create(self, value):
        return {"tag": self.tag, **self.request.require("execute")(value)}
""")
    modules = r.registry.require("module", ModuleComponent)
    modules.load_module(root, module_id="test/variant")
    try:
        for tag in ("one", "two"):
            app = r.compositions.create_instance(
                CompositionInstanceSpec(tag, "test/variant/local", {"tag": tag}, root),
                owner_scope_id="variant",
            )
            value = app.api.require("execute")({"create": {"manager_id": "id"}})
            assert value["create"]["tag"] == tag
            assert "token" not in json.dumps(value)
        with pytest.raises(ResourceNotFound):
            r.controller.context_info(context_id="id")
    finally:
        for tag in ("one", "two"):
            r.compositions.destroy_instance("variant", tag)
        modules.unload_module("test/variant")


def test_context_access_strand_validates_explicit_native_access(real_manager):
    r = real_manager
    instance = r.compositions.create_instance(CompositionInstanceSpec(
        "strand", "dix/roba/context_access_strand", {}, r.root), owner_scope_id="test")
    try:
        value = {"context_locator": "unix:/tmp/example.sock", "token": "example"}
        assert instance.api.require("execute")(value) == value
        with pytest.raises(ValueError):
            instance.api.require("execute")({"context_locator": "id:wrong", "token": "example"})
    finally:
        r.compositions.destroy_instance("test", "strand")
