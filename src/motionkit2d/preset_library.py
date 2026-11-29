"""Load project catalogs without treating historical capability labels as runtime.

Adapters are explicit Python callbacks owned by a project. Catalog data never
selects/imports a Python symbol or executes a module.
"""
from copy import deepcopy
import json
from pathlib import Path


class PresetLibrary:
    def __init__(self):
        self._presets={}
        self._adapters={}

    def load_catalog(self,path):
        data=json.loads(Path(path).read_text(encoding='utf-8-sig'))
        category=data['category']; presets=data['presets']
        if not isinstance(category,str) or not isinstance(presets,list): raise ValueError('Invalid catalog')
        pending={}
        for preset in presets:
            id=preset['id']
            if not isinstance(id,str) or not id or id in self._presets or id in pending: raise ValueError('Duplicate/invalid preset id')
            if not isinstance(preset.get('params',{}),dict): raise ValueError('Preset params must be an object')
            pending[id]={'category':category,**deepcopy(preset)}
        self._presets.update(pending)
        return self

    def register_adapter(self,category,factory):
        if category in self._adapters or not callable(factory): raise ValueError('Category adapter must be unique and callable')
        self._adapters[category]=factory

    def describe(self):
        return [dict(id=id,category=p['category'],historical_capability=p.get('capability','unverified'),
            adapter_registered=p['category'] in self._adapters) for id,p in self._presets.items()]

    def resolve(self,id,**parameter_overrides):
        preset=deepcopy(self._presets[id]); category=preset['category']
        if category not in self._adapters: raise ValueError(f'Preset {id}: no adapter registered for {category}')
        preset['params']={**preset.get('params',{}),**parameter_overrides}
        return self._adapters[category](preset)
