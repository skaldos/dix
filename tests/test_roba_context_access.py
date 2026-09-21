from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_PATH = Path(__file__).parents[1] / "modules/dix/roba/compositions/context_access/runtime.py"
_SPEC = importlib.util.spec_from_file_location("roba_access_test", _PATH)
assert _SPEC and _SPEC.loader
mod = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(mod)


class Control:
    def require(self, name):
        assert name == "credentials"
        return lambda ident: {"context_locator": "unix:/tmp/c.sock", "owner_token": "secret"}


def runtime():
    return mod.Runtime(context=None, config={}, roba_context=Control())


def test_resolve_and_control_detach():
    value = {"context_locator": "unix:/tmp/c.sock", "token": "secret"}
    assert runtime().resolve(value) == value
    assert runtime().resolve(value) is not value
    assert runtime().from_context("c") == value


def test_tokenless_capability_socket_is_explicit_and_detached():
    access = {"context_locator": "unix:/tmp/capability.sock", "token": None}
    assert runtime().resolve(access) == access
    assert runtime().resolve(access) is not access


@pytest.mark.parametrize("value", [None, {}, {"context_locator": "id:c", "token": "secret"},
    {"context_locator": "unix:relative", "token": "secret"},
    {"context_locator": "secret", "token": "secret"},
    {"context_locator": "unix:/tmp/c.sock", "token": " "}])
def test_invalid_access_is_sanitized(value):
    with pytest.raises(ValueError) as caught:
        runtime().resolve(value)
    assert "secret" not in str(caught.value)
