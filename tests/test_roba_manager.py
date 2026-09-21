from __future__ import annotations

import importlib.util
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest
from roba import ResourceNotFound

_PATH = Path(__file__).parents[1] / "modules/dix/roba/compositions/manager/runtime.py"
_SPEC = importlib.util.spec_from_file_location("roba_manager_test", _PATH)
assert _SPEC and _SPEC.loader
mod = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(mod)


class Remote:
    def __init__(self, name, world):
        self.name, self.world = name, world
        self.values = {}
        self.token_values = {"owner": "owner-secret"}
        self.locator = "unix:/tmp/target.sock"

    def state(self):
        return deepcopy(self.values)

    def get(self, key, default=None):
        return deepcopy(self.values.get(key, default))

    def change(self, op, action):
        mark = f"{self.name}.{op}"
        fail = self.world.fail == mark
        if fail:
            self.world.fail = None
            if not self.world.after:
                raise RuntimeError("secret-marker")
        action()
        if fail:
            raise RuntimeError("secret-marker")

    def set(self, key, value):
        self.change("set", lambda: self.values.__setitem__(key, deepcopy(value)))

    def delete(self, key):
        self.change("delete", lambda: self.values.pop(key, None))

    def connect(self):
        return {}

    def tokens(self):
        return [{"id": key} for key in self.token_values]

    def token_create(self, token_id, **kwargs):
        self.change("token_create", lambda: self.token_values.__setitem__(token_id, "token-secret"))
        return {"token": "token-secret"}

    def token_delete(self, token_id):
        self.change("token_delete", lambda: self.token_values.pop(token_id, None))


@pytest.fixture
def fake():
    w = SimpleNamespace(fail=None, after=False, deleted=False)
    w.registry = Remote("registry", w)
    w.old, w.new, w.data = Remote("old", w), Remote("new", w), Remote("data", w)
    control = SimpleNamespace(
        require=lambda name: (
            lambda *args: {
                "owner_token": "owner-secret",
                "context_locator": "unix:/tmp/target.sock",
            }
        )
    )
    access = SimpleNamespace(require=lambda name: lambda v: dict(v))
    w.runtime = mod.Runtime(context=None, config={}, control=control, context_access=access)
    w.runtime._registry = lambda: w.registry
    w.runtime._owner = lambda ident: w.data
    w.runtime._manager = lambda ident: ({"old": w.old, "new": w.new}[ident], {})

    def info(**kwargs):
        if w.deleted:
            raise ResourceNotFound("missing")

    w.runtime._controller = lambda: SimpleNamespace(context_info=info)
    return w


@pytest.mark.parametrize("after", [False, True])
@pytest.mark.parametrize("stage", ["data.token_create", "registry.set", "old.set"])
def test_assign_compensates_every_write_without_touching_owner(fake, stage, after):
    fake.fail, fake.after = stage, after
    with pytest.raises(mod.ManagementError) as caught:
        fake.runtime.assign("old", "data", "token", ["write"])
    assert "secret-marker" not in str(caught.value)
    assert caught.value.primary.args == ("secret-marker",)
    assert fake.registry.values == fake.old.values == {}
    assert fake.data.token_values == {"owner": "owner-secret"}


@pytest.mark.parametrize("after", [False, True])
@pytest.mark.parametrize("stage", ["new.set", "old.delete", "registry.set"])
def test_rebind_compensates_every_write_and_retains_credentials(fake, stage, after):
    entry = fake.runtime.assign("old", "data", "token", ["read"])
    original = deepcopy(fake.registry.values)
    projection = deepcopy(fake.old.values)
    tokens = deepcopy(fake.data.token_values)
    fake.fail, fake.after = stage, after
    with pytest.raises(mod.ManagementError):
        fake.runtime.rebind(entry["assignment_id"], "new")
    assert fake.registry.values == original
    assert fake.old.values == projection
    assert fake.new.values == {}
    assert fake.data.token_values == tokens


@pytest.mark.parametrize("after", [False, True])
@pytest.mark.parametrize("stage", ["old.delete", "registry.set"])
def test_detach_compensates_every_write(fake, stage, after):
    entry = fake.runtime.assign("old", "data")
    original, projection = deepcopy(fake.registry.values), deepcopy(fake.old.values)
    fake.fail, fake.after = stage, after
    with pytest.raises(mod.ManagementError):
        fake.runtime.detach(entry["assignment_id"])
    assert fake.registry.values == original
    assert fake.old.values == projection
    assert fake.data.token_values == {"owner": "owner-secret"}


def test_cleanup_failure_retains_primary_and_reports_only_safe_step(fake):
    fake.fail = "old.set"
    fake.data.token_delete = lambda **kwargs: (_ for _ in ()).throw(RuntimeError("token-secret"))
    with pytest.raises(mod.ManagementError) as caught:
        fake.runtime.assign("old", "data", "token", ["read"])
    assert caught.value.primary.args == ("secret-marker",)
    assert caught.value.cleanup_failures
    assert "token-secret" not in str(caught.value)
    assert "secret-marker" not in str(caught.value)


def test_owner_and_reused_token_never_revoked(fake):
    entry = fake.runtime.assign("old", "data")
    fake.deleted = True
    result = fake.runtime.rebind(entry["assignment_id"], "new")
    assert result["token_id"] == "owner"
    assert fake.runtime.credentials(entry["assignment_id"])["token"] == "owner-secret"
    assert fake.data.token_values == {"owner": "owner-secret"}


@pytest.mark.parametrize(
    "kind,caps",
    [("owner", ["read"]), ("token", []), ("token", ["owner"]), ("token", "read"), ("bad", [])],
)
def test_rights_validation_precedes_effects(fake, kind, caps):
    with pytest.raises((ValueError, TypeError)):
        fake.runtime.assign("old", "data", kind, caps)
    assert fake.registry.values == fake.old.values == {}
    assert len(fake.data.token_values) == 1


def test_failed_old_manager_connection_is_not_treated_as_missing(fake):
    entry = fake.runtime.assign("old", "data")

    def denied(**kwargs):
        raise RuntimeError("denied")

    fake.runtime._controller = lambda: SimpleNamespace(context_info=denied)
    with pytest.raises(RuntimeError, match="denied"):
        fake.runtime.rebind(entry["assignment_id"], "new")
    assert fake.new.values == {}


def test_nested_workflow_preserves_inner_cleanup_evidence():
    original = RuntimeError("secret-marker")
    first = mod.ManagementError("assign safe-id", original, ["token safe-id (RuntimeError)"])
    second = mod.ManagementError("create assigned context safe-id", first, [])
    assert second.primary is original
    assert second.cleanup_failures == first.cleanup_failures
    assert "token safe-id" in str(second)
    assert "secret-marker" not in str(second)
