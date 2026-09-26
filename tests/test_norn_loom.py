from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from dix.core import CompositionComponent, ModuleComponent, create_core_component_registry
from dix.core.composition import CompositionComponentError, CompositionInstanceSpec
from dix.modules import first_party_module_path

BASE_SPEC = """
[loom]
id = "proof"

[[entry]]
target = "source"
value = true

[objects.source]
description = "Source value"
strand = "value"

[[objects.source.offers]]
target = "effect"
fields = ["name"]

[objects.effect]
description = "Apply the effect"
strand = "value"
knot = "operations"
field = "apply"

[[objects.effect.offers]]
target = "result"
value = true

[objects.result]
description = "Effect result"
strand = "value"
offers = []
"""


def _components() -> tuple[ModuleComponent, CompositionComponent]:
    registry = create_core_component_registry()
    modules = registry.require("module", ModuleComponent)
    compositions = registry.require("composition", CompositionComponent)
    modules.load_module(first_party_module_path("dix/norn"), module_id="dix/norn")
    return modules, compositions


def _write_composition(root: Path, name: str, spec: str, runtime: str) -> Path:
    target = root / "compositions" / name
    target.mkdir(parents=True)
    (target / "composition.toml").write_text(spec)
    (target / "runtime.py").write_text(runtime)
    return target


def _write_owner_module(
    root: Path,
    *,
    loom_spec: str = BASE_SPEC,
    loom_path: str = "loom.toml",
    value_function: str = "execute",
    async_value: bool = False,
    async_handler: bool = False,
    operations_function: str | None = None,
    async_operations: bool = False,
) -> Path:
    _write_composition(
        root,
        "value",
        f'''[composition]\nid = "value"\n[functions.{value_function}]\n''',
        (
            "class Runtime:\n"
            "    def __init__(self, *, context, config): self.calls = []\n"
            f"    {'async ' if async_value else ''}def {value_function}(self, value):\n"
            "        self.calls.append(value)\n"
            "        if value == {'fail': True}: raise LookupError('strand-failure')\n"
            "        return dict(value) if isinstance(value, dict) else value\n"
        ),
    )
    if operations_function is None:
        operations_dependency = '''[compositions.operations]
use = "dix/norn/knot"
config = { model = "knot.toml" }
'''
    else:
        _write_composition(
            root,
            "operations",
            f'''[composition]\nid = "operations"\n[functions.{operations_function}]\n''',
            (
                "class Runtime:\n"
                "    def __init__(self, *, context, config): self.calls = []\n"
                f"    {'async ' if async_operations else ''}def {operations_function}(self, value):\n"
                "        self.calls.append(value)\n"
                "        return {'apply': value['apply']}\n"
            ),
        )
        operations_dependency = '''[compositions.operations]
use = "test/loom/operations"
'''
    owner = _write_composition(
        root,
        "owner",
        f'''[composition]
id = "owner"

[compositions.value]
use = "test/loom/value"

{operations_dependency}

[compositions.loom]
use = "dix/norn/loom"
config = {{ spec = "{loom_path}" }}

[functions.execute]
[functions.handle_apply]
''',
        (
            "class Runtime:\n"
            "    def __init__(self, *, context, config, value, operations, loom):\n"
            "        self.loom = loom\n"
            "        self.calls = []\n"
            "    def execute(self, value, object_id=None):\n"
            "        return self.loom.require('execute')(value, object_id)\n"
            f"    {'async ' if async_handler else ''}def handle_apply(self, value):\n"
            "        self.calls.append(value)\n"
            "        if value.get('name') == 'fail': raise RuntimeError('handler-failure')\n"
            "        return {'name': 'handled:' + value['name'], 'members': [23, 42]}\n"
        ),
    )
    (owner / "knot.toml").write_text(
        """[knot]
id = "operations"

[fields.apply]
strand = "value"
handler = "handle_apply"
"""
    )
    (owner / "loom.toml").write_text(loom_spec)
    return owner


def _create_owner(
    tmp_path: Path,
    *,
    loom_spec: str = BASE_SPEC,
    loom_path: str = "loom.toml",
    value_function: str = "execute",
    async_value: bool = False,
    async_handler: bool = False,
    operations_function: str | None = None,
    async_operations: bool = False,
    scope: str = "test",
    instance_id: str = "owner",
):
    module = tmp_path / f"module-{scope}-{instance_id}"
    owner = _write_owner_module(
        module,
        loom_spec=loom_spec,
        loom_path=loom_path,
        value_function=value_function,
        async_value=async_value,
        async_handler=async_handler,
        operations_function=operations_function,
        async_operations=async_operations,
    )
    modules, compositions = _components()
    modules.load_module(module, module_id="test/loom")
    instance = compositions.create_instance(
        CompositionInstanceSpec(instance_id, "test/loom/owner", {}, tmp_path),
        owner_scope_id=scope,
    )
    return owner, compositions, instance


def _root_cause(error: BaseException) -> BaseException:
    current = error
    while current.__cause__ is not None:
        current = current.__cause__
    return current


def test_object_reference_materializes_exact_closed_shape(tmp_path: Path) -> None:
    _modules, compositions = _components()
    instance = compositions.create_instance(
        CompositionInstanceSpec("reference", "dix/norn/object_reference", {}, tmp_path),
        owner_scope_id="reference",
    )
    execute = instance.api.require("execute")
    raw = {"object_id": "members", "description": "Member IDs", "value": [23, 42]}

    result = execute(raw)

    assert result == raw
    assert result is not raw
    assert tuple(result) == ("object_id", "description", "value")
    with pytest.raises(Exception, match="additional_field"):
        execute({**raw, "kind": "forbidden"})
    with pytest.raises(Exception, match="non-empty"):
        execute({**raw, "object_id": " "})
    with pytest.raises(Exception, match="non-empty"):
        execute({**raw, "description": ""})


def test_loom_entry_and_selected_effect_are_closed_references(tmp_path: Path) -> None:
    _owner, _compositions, instance = _create_owner(tmp_path)
    execute = instance.api.require("execute")

    entries = execute({"name": "alpha", "ignored": 9})
    assert entries == [
        {
            "object_id": "source",
            "description": "Source value",
            "value": {"name": "alpha", "ignored": 9},
        }
    ]
    assert instance.runtime.calls == []

    offers = execute(entries[0]["value"], entries[0]["object_id"])
    assert offers == [
        {
            "object_id": "effect",
            "description": "Apply the effect",
            "value": {"name": "alpha"},
        }
    ]
    result = execute(offers[0]["value"], offers[0]["object_id"])
    assert result == [
        {
            "object_id": "result",
            "description": "Effect result",
            "value": {"name": "handled:alpha", "members": [23, 42]},
        }
    ]
    assert instance.runtime.calls == [{"name": "alpha"}]
    assert execute(result[0]["value"], result[0]["object_id"]) == []


def test_loom_knot_receives_only_selected_field_and_errors_keep_identity(tmp_path: Path) -> None:
    _owner, compositions, instance = _create_owner(tmp_path)
    expected = RuntimeError("handler-failure")
    instance.runtime.calls.clear()

    with pytest.raises(RuntimeError, match="handler-failure"):
        instance.api.require("execute")({"name": "fail"}, "effect")

    assert instance.runtime.calls == [{"name": "fail"}]
    value_runtime = compositions.require_instance("test", "owner/value").runtime
    assert value_runtime.calls == [{"name": "fail"}, {"name": "fail"}]
    del expected  # The domain error type/message is preserved rather than converted by Loom.


def test_loom_calls_bound_knot_with_exactly_selected_field(tmp_path: Path) -> None:
    _owner, compositions, instance = _create_owner(
        tmp_path,
        operations_function="execute",
    )

    result = instance.api.require("execute")({"name": "alpha"}, "effect")

    operations = compositions.require_instance("test", "owner/operations").runtime
    assert operations.calls == [{"apply": {"name": "alpha"}}]
    assert result[0]["value"] == {"name": "alpha"}


def test_array_value_is_one_reference_and_multiple_offers_keep_order(tmp_path: Path) -> None:
    spec = """
[loom]
id = "arrays"
[[entry]]
target = "members"
value = true
[objects.members]
description = "Members"
strand = "value"
[[objects.members.offers]]
target = "first"
value = true
[[objects.members.offers]]
target = "second"
value = true
[objects.first]
description = "First"
strand = "value"
offers = []
[objects.second]
description = "Second"
strand = "value"
offers = []
"""
    _owner, _compositions, instance = _create_owner(tmp_path, loom_spec=spec)
    execute = instance.api.require("execute")

    entry = execute([23, 42])
    assert len(entry) == 1
    assert entry[0]["value"] == [23, 42]
    assert [item["object_id"] for item in execute(entry[0]["value"], "members")] == [
        "first",
        "second",
    ]


def test_projection_failure_stops_before_later_target_calls(tmp_path: Path) -> None:
    spec = BASE_SPEC.replace(
        'fields = ["name"]',
        'fields = ["missing"]\n\n[[objects.source.offers]]\ntarget = "result"\nvalue = true',
    )
    _owner, compositions, instance = _create_owner(tmp_path, loom_spec=spec)
    execute = instance.api.require("execute")
    value_runtime = compositions.require_instance("test", "owner/value").runtime
    execute({"name": "alpha"})
    before = len(value_runtime.calls)

    with pytest.raises(Exception, match="missing fields"):
        execute({"name": "alpha"}, "source")

    assert len(value_runtime.calls) == before + 1


def test_field_projection_rejects_non_mapping_without_target_call(tmp_path: Path) -> None:
    _owner, compositions, instance = _create_owner(tmp_path)
    value_runtime = compositions.require_instance("test", "owner/value").runtime
    before = len(value_runtime.calls)

    with pytest.raises(Exception, match="requires a mapping"):
        instance.api.require("execute")(["not", "a", "mapping"], "source")

    assert len(value_runtime.calls) == before + 1


def test_unknown_object_id_calls_no_strand_or_knot(tmp_path: Path) -> None:
    _owner, compositions, instance = _create_owner(tmp_path)
    value_runtime = compositions.require_instance("test", "owner/value").runtime

    with pytest.raises(Exception, match="unknown Loom object_id") as captured:
        instance.api.require("execute")({"name": "alpha"}, "missing")

    assert type(captured.value).__name__ == "LoomObjectError"
    assert value_runtime.calls == []
    assert instance.runtime.calls == []


@pytest.mark.parametrize(
    ("spec", "match"),
    [
        (BASE_SPEC.replace('id = "proof"', 'id = ""'), "non-empty"),
        (BASE_SPEC.replace('description = "Source value"', 'description = ""'), "non-empty"),
        (BASE_SPEC.replace('strand = "value"', 'strand = "bad.name"', 1), "flat identifier"),
        (BASE_SPEC.replace('target = "source"', 'target = "missing"', 1), "unknown target"),
        (BASE_SPEC.replace("value = true", "value = false", 1), "must be true"),
        (BASE_SPEC.replace("value = true", 'fields = ["name", "name"]', 1), "duplicates"),
        (BASE_SPEC.replace("value = true", 'fields = []', 1), "non-empty array"),
        (BASE_SPEC.replace('knot = "operations"\n', "", 1), "knot and field together"),
        (BASE_SPEC.replace('field = "apply"\n', "", 1), "knot and field together"),
        (
            BASE_SPEC.replace(
                '[objects.result]\n',
                '[objects." result "]\ndescription = "Duplicate"\nstrand = "value"\noffers = []\n\n'
                '[objects.result]\n',
            ),
            "duplicate normalized object ID",
        ),
        (BASE_SPEC.replace('[loom]\nid = "proof"', '[loom]\nid = "proof"\nextra = true'), "unknown"),
    ],
)
def test_invalid_loom_specs_abort_before_graph_visibility(
    tmp_path: Path,
    spec: str,
    match: str,
) -> None:
    module = tmp_path / "invalid"
    _write_owner_module(module, loom_spec=spec)
    modules, compositions = _components()
    modules.load_module(module, module_id="test/loom")

    with pytest.raises(CompositionComponentError) as captured:
        compositions.create_instance(
            CompositionInstanceSpec("owner", "test/loom/owner", {}, tmp_path),
            owner_scope_id="invalid",
        )

    assert match in str(_root_cause(captured.value))
    assert compositions.instances(scope_id="invalid") == ()


@pytest.mark.parametrize("configured", ["missing.toml", "directory", "../outside.toml"])
def test_loom_spec_path_rejects_missing_directory_and_escape(
    tmp_path: Path,
    configured: str,
) -> None:
    module = tmp_path / "invalid-path"
    owner = _write_owner_module(module, loom_path=configured)
    (owner / "directory").mkdir()
    (owner.parent / "outside.toml").write_text(BASE_SPEC)
    modules, compositions = _components()
    modules.load_module(module, module_id="test/loom")

    with pytest.raises(CompositionComponentError) as captured:
        compositions.create_instance(
            CompositionInstanceSpec("owner", "test/loom/owner", {}, tmp_path),
            owner_scope_id="invalid",
        )
    assert "path" in str(_root_cause(captured.value))


def test_loom_spec_path_rejects_absolute_and_symlink_escape(tmp_path: Path) -> None:
    outside = tmp_path / "outside.toml"
    outside.write_text(BASE_SPEC)
    module = tmp_path / "symlink"
    owner = _write_owner_module(module, loom_path="link.toml")
    modules, compositions = _components()
    modules.load_module(module, module_id="test/loom")
    (owner / "link.toml").symlink_to(outside)
    with pytest.raises(CompositionComponentError) as captured:
        compositions.create_instance(
            CompositionInstanceSpec("owner", "test/loom/owner", {}, tmp_path),
            owner_scope_id="symlink",
        )
    assert "escapes" in str(_root_cause(captured.value))

    other = tmp_path / "absolute"
    _write_owner_module(other, loom_path=str(outside))
    modules, compositions = _components()
    modules.load_module(other, module_id="test/loom")
    with pytest.raises(CompositionComponentError) as captured:
        compositions.create_instance(
            CompositionInstanceSpec("owner", "test/loom/owner", {}, tmp_path),
            owner_scope_id="absolute",
        )
    assert "relative" in str(_root_cause(captured.value))


@pytest.mark.parametrize(
    (
        "spec",
        "value_function",
        "async_value",
        "async_handler",
        "operations_function",
        "async_operations",
        "match",
    ),
    [
        (
            BASE_SPEC.replace('strand = "value"', 'strand = "missing"', 1),
            "execute", False, False, None, False,
            "does not declare composition dependency alias: missing",
        ),
        (BASE_SPEC, "validate", False, False, None, False,
         "undeclared dependency value.execute"),
        (BASE_SPEC, "execute", True, False, None, False,
         "synchronous: dependency value.execute"),
        (BASE_SPEC, "execute", False, True, None, False,
         "synchronous: owner function handle_apply"),
        (
            BASE_SPEC.replace('knot = "operations"', 'knot = "missing"'),
            "execute", False, False, None, False,
            "does not declare composition dependency alias: missing",
        ),
        (BASE_SPEC, "execute", False, False, "validate", False,
         "undeclared dependency operations.execute"),
        (BASE_SPEC, "execute", False, False, "execute", True,
         "synchronous: dependency operations.execute"),
    ],
)
def test_invalid_owner_bindings_abort_before_graph_visibility(
    tmp_path: Path,
    spec: str,
    value_function: str,
    async_value: bool,
    async_handler: bool,
    operations_function: str | None,
    async_operations: bool,
    match: str,
) -> None:
    module = tmp_path / "binding"
    _write_owner_module(
        module,
        loom_spec=spec,
        value_function=value_function,
        async_value=async_value,
        async_handler=async_handler,
        operations_function=operations_function,
        async_operations=async_operations,
    )
    modules, compositions = _components()
    modules.load_module(module, module_id="test/loom")

    with pytest.raises(CompositionComponentError, match=match):
        compositions.create_instance(
            CompositionInstanceSpec("owner", "test/loom/owner", {}, tmp_path),
            owner_scope_id="binding",
        )
    assert compositions.instances(scope_id="binding") == ()


def test_loom_cannot_be_created_without_immediate_owner(tmp_path: Path) -> None:
    (tmp_path / "loom.toml").write_text(BASE_SPEC)
    _modules, compositions = _components()

    with pytest.raises(CompositionComponentError, match="requires an immediate"):
        compositions.create_instance(
            CompositionInstanceSpec(
                "loom",
                "dix/norn/loom",
                {"spec": "loom.toml"},
                tmp_path,
            ),
            owner_scope_id="root",
        )


def test_same_object_ids_are_isolated_between_loom_instances(tmp_path: Path) -> None:
    first_owner, first_compositions, first = _create_owner(
        tmp_path / "first", scope="first", instance_id="owner"
    )
    second_spec = BASE_SPEC.replace("Source value", "Independent source")
    second_owner, second_compositions, second = _create_owner(
        tmp_path / "second", loom_spec=second_spec, scope="second", instance_id="owner"
    )

    assert first.api.require("execute")({"name": "a"})[0]["description"] == "Source value"
    assert second.api.require("execute")({"name": "b"})[0]["description"] == "Independent source"
    assert first_owner != second_owner
    assert first_compositions is not second_compositions


def test_norn_wheel_contains_loom_and_object_reference(tmp_path: Path) -> None:
    repository = Path(__file__).resolve().parents[1]
    output = tmp_path / "wheel"
    subprocess.run(
        ["uv", "build", "--wheel", "--no-sources", "--out-dir", str(output)],
        cwd=repository,
        check=True,
        text=True,
        capture_output=True,
    )
    wheel = next(output.glob("*.whl"))
    command = (
        "from dix.modules import first_party_module_path; "
        "p=first_party_module_path('dix/norn'); "
        "assert (p/'compositions/loom/composition.toml').is_file(); "
        "assert (p/'compositions/loom/runtime.py').is_file(); "
        "assert (p/'compositions/object_reference/model.toml').is_file(); "
        "print('wheel-norn-loom=ok')"
    )
    completed = subprocess.run(
        [
            "uv",
            "run",
            "--isolated",
            "--no-project",
            "--python",
            sys.executable,
            "--with",
            str(wheel),
            "python",
            "-c",
            command,
        ],
        cwd=tmp_path,
        check=False,
        text=True,
        capture_output=True,
    )
    assert completed.returncode == 0, completed.stderr
    assert completed.stdout == "wheel-norn-loom=ok\n"
