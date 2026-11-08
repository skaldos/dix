"""Explicit native Builder test/maintainer graph; no plugin lookup or module repair."""
from __future__ import annotations

import sys
from pathlib import Path

from dix.core import CompositionComponent, ModuleComponent, create_core_component_registry
from dix.core.composition import CompositionInstanceSpec
from dix.modules import first_party_module_path


class Graph:
    def __init__(self, fixtures=None):
        self.before = {name for name in sys.modules if name.startswith('_dix_')}
        self.registry = create_core_component_registry()
        self.modules = self.registry.require('module', ModuleComponent)
        self.compositions = self.registry.require('composition', CompositionComponent)
        self.loaded, self.created = [], []
        try:
            for name in ('dix/norn', 'dix/builder'):
                self.modules.load_module(first_party_module_path(name), module_id=name)
                self.loaded.append(name)
            self.fixtures = fixtures or Path(__file__).resolve().parent
            self.modules.load_module(self.fixtures, module_id='local/builder')
            self.loaded.append('local/builder')
        except BaseException:
            self.close()
            raise

    def create(self, name='owner', *, ident=None):
        ident = ident or 'owner' + str(len(self.created))
        instance = self.compositions.create_instance(CompositionInstanceSpec(
            ident, 'local/builder/' + name, {}, self.fixtures), owner_scope_id='builder-proof')
        self.created.append(ident)
        return instance

    def child(self, instance, alias):
        return self.compositions.require_instance('builder-proof', instance.id + '/' + alias)

    def close(self):
        for ident in reversed(self.created):
            self.compositions.destroy_instance('builder-proof', ident)
        for name in reversed(self.loaded):
            self.modules.unload_module(name)
        assert {name for name in sys.modules if name.startswith('_dix_')} == self.before

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self.close()
