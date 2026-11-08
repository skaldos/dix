from __future__ import annotations

import json
import runpy
import shutil
from pathlib import Path

import pytest

from dix.core.composition import CompositionComponentError

FIXTURES = Path(__file__).parent / 'fixtures/builder'
Graph = runpy.run_path(str(FIXTURES / 'probe.py'))['Graph']


def modified(tmp_path):
    root = tmp_path / 'builder'
    shutil.copytree(FIXTURES, root, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    return root


def causes(error):
    chain = []
    while error is not None:
        chain.append(error)
        error = error.__cause__
    return chain


def test_exact_surface_validate_only_and_create_phase_value_identity():
    with Graph() as graph:
        owner = graph.create()
        builder = graph.child(owner, 'builder')
        boundary = graph.child(owner, 'boundary').runtime
        assert {f.id for f in builder.api.functions()} == {'validate', 'create'}
        assert tuple(builder.api.describe('validate').signature.parameters) == ('value',)
        assert tuple(builder.api.describe('create').signature.parameters) == ('value',)
        original = ['unchanged']
        validated = builder.api.require('validate')(original)
        assert boundary.calls == [('input', original)]
        assert validated is boundary.canonical and validated['canonical'] is original
        assert owner.runtime.products == [] and boundary.product is None
        boundary.calls.clear()
        product = owner.api.require('create')(original)
        assert [name for name, _value in boundary.calls] == ['input', 'handler', 'output']
        assert boundary.calls[0][1] is original
        assert boundary.calls[1][1] is boundary.canonical
        assert boundary.calls[2][1] is owner.runtime.products[0]
        assert product is boundary.product is owner.runtime.products[0]
        assert original == ['unchanged'] and product['built'] is boundary.canonical


@pytest.mark.parametrize('phase,expected', [('input', ['input']),
    ('handler', ['input', 'handler']), ('output', ['input', 'handler', 'output'])])
def test_original_errors_stop_each_later_phase_without_rollback(phase, expected):
    with Graph() as graph:
        owner = graph.create()
        boundary = graph.child(owner, 'boundary').runtime
        if phase == 'handler':
            owner.runtime.raise_handler = True
            error = owner.runtime.failure
        else:
            boundary.raise_phase = phase
            error = boundary.errors[phase]
        with pytest.raises(type(error)) as caught:
            owner.api.require('create')({'unchanged': True})
        assert caught.value is error
        assert [name for name, _value in boundary.calls] == expected
        assert len(owner.runtime.products) == int(phase == 'output')


def test_validate_error_identity_does_not_call_handler_or_output():
    with Graph() as graph:
        owner = graph.create()
        boundary = graph.child(owner, 'boundary').runtime
        boundary.raise_phase = 'input'
        with pytest.raises(ValueError) as error:
            owner.api.require('validate')('bad')
        assert error.value is boundary.errors['input']
        assert [name for name, _value in boundary.calls] == ['input']
        assert owner.runtime.products == []


def test_repeated_calls_and_same_alias_in_two_owners_are_independent():
    with Graph() as graph:
        first, second = graph.create(), graph.create()
        a = first.api.require('create')('same')
        b = first.api.require('create')('same')
        c = second.api.require('create')('other')
        assert a is not b and b is not c and a['built'] is not b['built']
        assert len(first.runtime.products) == 2 and len(second.runtime.products) == 1
        one, two = (graph.child(x, 'boundary').runtime for x in (first, second))
        assert [name for name, _value in one.calls] == ['input', 'handler', 'output'] * 2
        assert [name for name, _value in two.calls] == ['input', 'handler', 'output']
        assert c['built']['canonical'] == 'other'


def test_identical_aliases_can_bind_different_contracts_in_one_graph():
    with Graph() as graph:
        atomic, modeled = graph.create('atomic'), graph.create('modeled')
        assert atomic.api.require('create')('two') == 3
        assert modeled.api.require('create')({'name': 'Ada', 'count': 2}) == {
            'label': 'Ada', 'size': 2}
        assert atomic.runtime.calls == ['two']
        assert modeled.runtime.calls == [{'name': 'Ada', 'count': 2}]


@pytest.mark.parametrize('name,value,expected', [
    ('atomic', 'hello', 5),
    ('modeled', {'name': 'Ada', 'count': 3}, {'label': 'Ada', 'size': 3})])
def test_real_atomic_and_modeled_norn_contracts(name, value, expected):
    with Graph() as graph:
        owner = graph.create(name)
        assert owner.api.require('validate')(value) == value
        assert owner.runtime.calls == []
        assert owner.api.require('create')(value) == expected
        assert owner.runtime.calls == [value]
        bad = 42 if name == 'atomic' else {'name': [], 'count': 1}
        with pytest.raises(ValueError) as error:
            owner.api.require('create')(bad)
        assert type(error.value).__name__ == 'StrandInputValueError'
        assert owner.runtime.calls == [value]
        owner.runtime.invalid = True
        with pytest.raises(ValueError) as error:
            owner.api.require('create')(value)
        assert type(error.value).__name__ == 'StrandOutputValueError'
        assert len(owner.runtime.calls) == 2


BAD_CONFIGS = [{}, {'contract': 'boundary'}, {'handler': 'make'},
    {'contract': 'boundary', 'handler': 'make', 'extra': True},
    *({'contract': value, 'handler': 'make'} for value in ('', ' ', 'a.b', 'a/b', [], {}, 1, True)),
    *({'contract': 'boundary', 'handler': value} for value in ('', ' ', 'a.b', 'a/b', [], 1, True, 'validate', 'create'))]


def inline(config):
    def literal(value):
        if value is True:
            return 'true'
        if isinstance(value, str):
            return json.dumps(value)
        if isinstance(value, dict):
            return inline(value)
        return str(value)
    return '{' + ', '.join(key + '=' + literal(value) for key, value in config.items()) + '}'


@pytest.mark.parametrize('config', BAD_CONFIGS)
def test_invalid_config_rejected_in_native_graph_before_visibility(tmp_path, config):
    root = modified(tmp_path)
    path = root / 'compositions/owner/composition.toml'
    path.write_text(path.read_text().replace(
        'config = { contract = "boundary", handler = "make" }', 'config = ' + inline(config)))
    with Graph(root) as graph:
        with pytest.raises(CompositionComponentError) as caught:
            graph.create(ident='bad')
        assert any(type(error).__name__ == 'BuilderConfigurationError' for error in causes(caught.value))
        with pytest.raises(CompositionComponentError):
            graph.compositions.require_instance('builder-proof', 'bad')


@pytest.mark.parametrize('problem', ['alias', 'input', 'output', 'private-handler', 'missing-handler',
                                   'async-input', 'async-output', 'async-handler'])
def test_native_owner_finalization_rejects_missing_private_and_async_bindings(tmp_path, problem):
    root = modified(tmp_path)
    owner = root / 'compositions/owner/composition.toml'
    boundary = root / 'compositions/boundary/composition.toml'
    if problem == 'alias':
        owner.write_text(owner.read_text().replace('contract = "boundary"', 'contract = "missing"'))
    elif problem == 'missing-handler':
        owner.write_text(owner.read_text().replace('handler = "make"', 'handler = "missing"'))
    elif problem in ('input', 'output'):
        boundary.write_text(boundary.read_text().replace('[functions.process_' + problem + ']\n', ''))
    elif problem == 'private-handler':
        owner.write_text(owner.read_text().replace('[functions.make]\n', ''))
    else:
        part = problem.removeprefix('async-')
        path = root / ('compositions/owner/runtime.py' if part == 'handler' else 'compositions/boundary/runtime.py')
        method = 'make' if part == 'handler' else 'process_' + part
        path.write_text(path.read_text().replace('    def ' + method, '    async def ' + method))
    with Graph(root) as graph:
        with pytest.raises(CompositionComponentError) as caught:
            graph.create(ident='bad')
        assert any(type(error).__name__ == 'CompositionOwnerBindingError' for error in causes(caught.value))
        with pytest.raises(CompositionComponentError):
            graph.compositions.require_instance('builder-proof', 'bad')


@pytest.mark.parametrize('kind', ['contract', 'handler'])
def test_immediate_owner_never_falls_back_to_a_grandparent(tmp_path, kind):
    root = modified(tmp_path)
    owner = root / 'compositions/owner/composition.toml'
    before, after = (('contract = "boundary"', 'contract = "missing"') if kind == 'contract'
                     else ('handler = "make"', 'handler = "make_other"'))
    owner.write_text(owner.read_text().replace(before, after))
    parent = root / 'compositions/parent'; parent.mkdir()
    (parent / 'composition.toml').write_text('''[composition]
id="parent"
[compositions.missing]
use="local/builder/boundary"
[compositions.child]
use="local/builder/owner"
[functions.make_other]
''')
    (parent / 'runtime.py').write_text('''class Runtime:
    def __init__(self, *, context, config, missing, child): pass
    def make_other(self, value): return value
''')
    with Graph(root) as graph:
        with pytest.raises(CompositionComponentError) as caught:
            graph.create('parent', ident='parent')
        assert any(type(error).__name__ == 'CompositionOwnerBindingError' for error in causes(caught.value))
