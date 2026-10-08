from __future__ import annotations

import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from roba import RobaClient, TransportError, create_context, start_daemon, stop_daemon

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


def test_inspect_returns_authenticated_public_principal() -> None:
    runtime_root = TemporaryDirectory(prefix="dx189-access-")
    root = Path(runtime_root.name)
    environment = {
        "ROBA_RUNTIME_ROOT": str(root / "runtime"),
        "ROBA_LOGS_ROOT": str(root / "logs"),
    }
    daemon = start_daemon("data-access", timeout=5, env=environment)
    try:
        context = create_context(
            context_id="project",
            control=str(daemon.control_locator),
            control_token=daemon.control_token,
            env=environment,
        )
        owner_access = {
            "context_locator": str(context.direct_locator),
            "token": context.owner_token,
        }
        owner = RobaClient(env={}).context(
            locator=str(context.direct_locator), token=context.owner_token
        )
        owner.instance_create(instance_id="work")
        reader = owner.token_create(
            token_id="reader",
            read=["context", "instance:work"],
            write=["instance:work"],
        )

        owner_result = runtime().inspect(owner_access)
        assert owner_result["context"]["id"] == "project"
        assert owner_result["principal"]["owner"] is True
        assert "digest" not in owner_result["principal"]

        reader_result = runtime().inspect(
            {
                "context_locator": str(context.direct_locator),
                "token": reader["token"],
            }
        )
        assert reader_result["principal"]["owner"] is False
        assert reader_result["principal"]["access"] == {
            "context": ["read"],
            "instance:work": ["read", "write"],
        }
        with pytest.raises(TransportError, match="401"):
            runtime().inspect(
                {
                    "context_locator": str(context.direct_locator),
                    "token": "invalid",
                }
            )
    finally:
        stop_daemon(daemon="id:data-access", env=environment)
        runtime_root.cleanup()
