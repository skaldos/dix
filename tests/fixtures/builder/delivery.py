"""Explicit Source/sdist/Wheel/maintainer proof; intentionally no transport of local Products."""
from __future__ import annotations

import json
import runpy
import sys
from pathlib import Path

import dix
from dix.modules import first_party_module_path


def main():
    mode = sys.argv[1]
    root = Path(__file__).resolve().parents[3]
    builder = first_party_module_path('dix/builder')
    if mode == 'wheel':
        assert 'site-packages' in str(dix.__file__)
        assert builder.is_relative_to(Path(dix.__file__).parent / '_modules')
    else:
        assert mode in {'source', 'sdist'}
        assert Path(dix.__file__).resolve().is_relative_to(root / 'src')
        assert builder == (root / 'modules/dix/builder').resolve()
    Graph = runpy.run_path(str(Path(__file__).with_name('probe.py')))['Graph']
    with Graph() as graph:
        for name, value, result in [('atomic', 'hello', 5),
                                    ('modeled', {'name': 'Ada', 'count': 2}, {'label': 'Ada', 'size': 2})]:
            owner = graph.create(name)
            assert owner.api.require('validate')(value) == value
            assert owner.runtime.calls == []
            assert owner.api.require('create')(value) == result
            entry, = owner.api.require('execute')(value)
            assert entry['object_id'] == 'create' and entry['value'] == value
            product, = owner.api.require('execute')(entry['value'], 'create')
            assert product['object_id'] == 'product' and product['value'] == result
            assert owner.api.require('execute')(product['value'], 'product') == []
            assert len(owner.runtime.calls) == 2
            with_error = False
            try:
                owner.api.require('create')(None)
            except ValueError as error:
                assert type(error).__name__ == 'StrandInputValueError'
                with_error = True
            assert with_error and len(owner.runtime.calls) == 2
        owner = graph.create()
        inventory = {}
        for child in ('builder', 'loom'):
            instance = graph.child(owner, child)
            inventory[instance.definition_id] = [
                {'id': item.id, 'parameters': list(item.signature.parameters), 'async': item.is_async}
                for item in instance.api.functions()]
        owner.runtime.local = True
        a, = owner.api.require('execute')('local', 'create')
        b, = owner.api.require('execute')('local', 'create')
        assert a['value'] is owner.runtime.products[0] and b['value'] is owner.runtime.products[1]
        assert a['value'] is not b['value']
        try:
            json.dumps(a)
        except TypeError:
            pass
        else:
            raise AssertionError('A local Product unexpectedly acquired a transport representation')
    assert not {'roba', 'pydantic', 'visidata'} & set(sys.modules)
    print(json.dumps({'mode': mode, 'direct_surface': True, 'loom_surface': True,
        'atomic_and_modeled_norn': True, 'revalidated_selection': True, 'local_product_identity': True,
        'not_json_transport': True, 'new_handler_per_call': True, 'native_unload': True,
        'no_roba_dataspace_or_ui': True, 'no_optional_runtime_imports': True,
        'inventory': inventory}, sort_keys=True))


if __name__ == '__main__':
    main()
