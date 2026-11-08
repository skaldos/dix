from __future__ import annotations

import json
import runpy
import shutil
from pathlib import Path

import pytest

from dix.core.composition import CompositionComponentError

FIXTURES = Path(__file__).parent / 'fixtures/builder'
Graph = runpy.run_path(str(FIXTURES / 'probe.py'))['Graph']
DEFAULT = ('config = { builder = "builder", create_description = "Create local product", '
           'product_description = "Local product" }')


def causes(error):
    while error is not None:
        yield error
        error = error.__cause__


def test_real_closed_references_entry_create_terminal_and_no_cache():
    with Graph() as graph:
        owner = graph.create()
        loom = graph.child(owner, 'loom')
        contract = graph.child(owner, 'boundary').runtime
        assert {f.id for f in loom.api.functions()} == {'execute'}
        assert tuple(loom.api.describe('execute').signature.parameters) == ('value', 'object_id')
        entry, = owner.api.require('execute')({'raw': True})
        assert set(entry) == {'object_id', 'description', 'value'}
        assert entry == {'object_id': 'create', 'description': 'Create local product',
                         'value': {'canonical': {'raw': True}}}
        assert [phase for phase, _value in contract.calls] == ['input']
        assert owner.runtime.products == []
        result, = owner.api.require('execute')('new input', entry['object_id'])
        assert result == {'object_id': 'product', 'description': 'Local product',
                          'value': {'built': {'canonical': 'new input'}}}
        assert [phase for phase, _value in contract.calls] == ['input', 'input', 'handler', 'output']
        count = len(contract.calls)
        assert owner.api.require('execute')(object(), 'product') == []
        assert len(contract.calls) == count
        again, = owner.api.require('execute')('new input', 'create')
        assert again['value'] is not result['value'] and len(owner.runtime.products) == 2
        # The dependency is the actual native Norn ObjectReference, not a local dict facade.
        reference = graph.compositions.require_instance('builder-proof', owner.id + '/loom/reference')
        assert reference.definition_id == 'dix/norn/object_reference'
        with pytest.raises(ValueError) as error:
            reference.api.require('execute')({'object_id': '', 'description': 'x', 'value': None})
        assert type(error.value).__name__ == 'ObjectReferenceValueError'


@pytest.mark.parametrize('name,value', [('atomic', 'abc'), ('modeled', {'name': 'Ada', 'count': 2})])
def test_real_norn_entry_and_selected_call_validate_independently(name, value):
    with Graph() as graph:
        owner = graph.create(name)
        entry, = owner.api.require('execute')(value)
        assert entry['object_id'] == 'create' and owner.runtime.calls == []
        with pytest.raises(ValueError) as error:
            owner.api.require('execute')(None, entry['object_id'])
        assert type(error.value).__name__ == 'StrandInputValueError'
        assert owner.runtime.calls == []
        result, = owner.api.require('execute')(entry['value'], 'create')
        assert result['object_id'] == 'product' and len(owner.runtime.calls) == 1
        assert owner.api.require('execute')(None, 'product') == []


def test_nonserializable_local_product_identity_survives_real_object_reference():
    with Graph() as graph:
        owner = graph.create(); owner.runtime.local = True
        result, = owner.api.require('execute')('definition', 'create')
        assert result['value'] is owner.runtime.products[0]
        assert result['value'].definition['canonical'] == 'definition'
        with pytest.raises(TypeError):
            json.dumps(result)
        assert owner.api.require('execute')(result['value'], 'product') == []


@pytest.mark.parametrize('object_id', ['', ' ', 'unknown', 1, True, [], {}, b'create'])
def test_bad_selection_is_a_visible_local_error_without_builder_calls(object_id):
    with Graph() as graph:
        owner = graph.create()
        with pytest.raises(LookupError) as error:
            owner.api.require('execute')('raw', object_id)
        assert type(error.value).__name__ == 'BuilderLoomObjectError'
        assert graph.child(owner, 'boundary').runtime.calls == []
        assert owner.runtime.products == []


@pytest.mark.parametrize('selection,phase', [(None, 'input'), ('create', 'input'),
                                            ('create', 'handler'), ('create', 'output')])
def test_underlying_original_exception_identities_are_not_wrapped_or_emptied(selection, phase):
    with Graph() as graph:
        owner = graph.create()
        boundary = graph.child(owner, 'boundary').runtime
        if phase == 'handler':
            owner.runtime.raise_handler = True; original = owner.runtime.failure
        else:
            boundary.raise_phase = phase; original = boundary.errors[phase]
        with pytest.raises(type(original)) as error:
            owner.api.require('execute')('raw', selection)
        assert error.value is original
        assert [name for name, _value in boundary.calls] == {
            'input': ['input'], 'handler': ['input', 'handler'],
            'output': ['input', 'handler', 'output']}[phase]


def test_actual_object_reference_errors_propagate_and_do_not_undo_handler(monkeypatch):
    with Graph() as graph:
        owner = graph.create()
        strand = graph.compositions.require_instance('builder-proof', owner.id + '/loom/reference/strand')
        original = RuntimeError('reference-boundary')
        def fail(*args, **kwargs):
            raise original
        monkeypatch.setattr(strand.runtime, '_process', fail)
        with pytest.raises(RuntimeError) as error:
            owner.api.require('execute')('raw', 'create')
        assert error.value is original and len(owner.runtime.products) == 1
        assert owner.api.require('execute')(object(), 'product') == []


BAD_CONFIGS = [{}, {'builder': 'builder'},
    {'builder': 'builder', 'create_description': 'x', 'product_description': 'y', 'extra': True},
    *({'builder': value, 'create_description': 'x', 'product_description': 'y'}
      for value in ('', ' ', 'a.b', 'a/b', [], 1, True)),
    *({'builder': 'builder', 'create_description': value, 'product_description': 'y'}
      for value in ('', ' ', 1, [])),
    *({'builder': 'builder', 'create_description': 'x', 'product_description': value}
      for value in ('', ' ', 1, []))]


def inline(config):
    def literal(value):
        if value is True: return 'true'
        if isinstance(value, str): return json.dumps(value)
        return str(value)
    return '{' + ', '.join(key + '=' + literal(value) for key, value in config.items()) + '}'


@pytest.mark.parametrize('config', BAD_CONFIGS)
def test_closed_loom_config_is_checked_in_native_graph(tmp_path, config):
    root = tmp_path / 'module'; shutil.copytree(FIXTURES, root,
        ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    path = root / 'compositions/owner/composition.toml'
    path.write_text(path.read_text().replace(DEFAULT, 'config = ' + inline(config)))
    with Graph(root) as graph:
        with pytest.raises(CompositionComponentError) as error:
            graph.create(ident='bad')
        assert any(type(item).__name__ == 'BuilderLoomConfigurationError'
                   for item in causes(error.value))
        with pytest.raises(CompositionComponentError):
            graph.compositions.require_instance('builder-proof', 'bad')


@pytest.mark.parametrize('problem', ['missing-alias', 'missing-validate', 'missing-create',
                                   'async-validate', 'async-create'])
def test_loom_uses_only_synchronous_exposed_immediate_builder_capability(tmp_path, problem):
    root = tmp_path / 'module'; shutil.copytree(FIXTURES, root,
        ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    path = root / 'compositions/owner/composition.toml'
    if problem == 'missing-alias':
        path.write_text(path.read_text().replace('builder = "builder"', 'builder = "absent"'))
    else:
        # Source-declared fixture capability, not a Fake API injected into the runtime.
        cap = root / 'compositions/capability'; cap.mkdir()
        methods = {'validate': '', 'create': ''}
        if problem.startswith('missing-'): methods.pop(problem.removeprefix('missing-'))
        else: methods[problem.removeprefix('async-')] = 'async '
        (cap/'composition.toml').write_text('[composition]\nid="capability"\n'+
            ''.join('[functions.'+method+']\n' for method in methods))
        (cap/'runtime.py').write_text('class Runtime:\n    def __init__(self, *, context, config): pass\n'+
            ''.join('    '+prefix+'def '+method+'(self, value): return value\n'
                    for method, prefix in methods.items()))
        text = path.read_text().replace('builder = "builder"', 'builder = "capability"')
        path.write_text(text+'\n[compositions.capability]\nuse="local/builder/capability"\n')
        runtime = root / 'compositions/owner/runtime.py'
        runtime.write_text(runtime.read_text().replace('config, boundary, builder, loom):',
                                                       'config, boundary, builder, loom, capability):'))
    with Graph(root) as graph:
        with pytest.raises(CompositionComponentError) as error:
            graph.create(ident='bad')
        assert any(type(item).__name__ == 'CompositionOwnerBindingError'
                   for item in causes(error.value))
        with pytest.raises(CompositionComponentError):
            graph.compositions.require_instance('builder-proof', 'bad')


@pytest.mark.parametrize('use,config', [
    ('dix/builder/create', {'contract': 'boundary', 'handler': 'make'}),
    ('dix/builder/loom', {'builder': 'builder', 'create_description': 'x', 'product_description': 'y'})])
def test_neither_surface_can_bind_without_an_immediate_composition_owner(use, config):
    from dix.core.composition import CompositionInstanceSpec

    with Graph() as graph, pytest.raises(CompositionComponentError, match='immediate composition owner'):
        graph.compositions.create_instance(CompositionInstanceSpec(
            'unowned', use, config, FIXTURES), owner_scope_id='builder-proof')


def test_loom_does_not_resolve_builder_alias_on_a_grandparent(tmp_path):
    root = tmp_path / 'module'; shutil.copytree(FIXTURES, root,
        ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    path = root / 'compositions/owner/composition.toml'
    path.write_text(path.read_text().replace('builder = "builder"', 'builder = "absent"'))
    capability = root / 'compositions/capability'; capability.mkdir()
    (capability/'composition.toml').write_text('''[composition]
id="capability"
[functions.validate]
[functions.create]
''')
    (capability/'runtime.py').write_text('''class Runtime:
    def __init__(self, *, context, config): pass
    def validate(self, value): return value
    def create(self, value): return value
''')
    parent = root / 'compositions/parent'; parent.mkdir()
    (parent/'composition.toml').write_text('''[composition]
id="parent"
[compositions.absent]
use="local/builder/capability"
[compositions.child]
use="local/builder/owner"
''')
    (parent/'runtime.py').write_text('''class Runtime:
    def __init__(self, *, context, config, absent, child): pass
''')
    with Graph(root) as graph:
        with pytest.raises(CompositionComponentError) as error:
            graph.create('parent')
        assert any(type(item).__name__ == 'CompositionOwnerBindingError'
                   for item in causes(error.value))
