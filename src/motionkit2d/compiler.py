"""Strict, data-only JSON episode compiler. No imports, eval or code execution."""
import json
from dataclasses import fields
from pathlib import Path

from .audio import AudioCue
from .camera import Camera2D
from .catalog import catalog
from .characters import Face, Action
from .effects import Key, Track
from .environments import Environment
from .layout import Rect
from .rig import Appearance, Character, Prop, Transform, Attachment
from .scene_graph import Node, SceneGraph
from .timeline import Scene, Transition, Video
from .typography import AnimatedText
from .visual_effects import effects_registry


class ManifestError(ValueError):
    pass


def _object(value,allowed,context):
    if not isinstance(value,dict): raise ManifestError(f'{context}: expected object')
    unknown=value.keys()-set(allowed)
    if unknown: raise ManifestError(f'{context}: unknown fields {sorted(unknown)}')
    return value


def _track(value):
    if not isinstance(value,dict): return value
    _object(value,{'keys'},'track')
    if not isinstance(value.get('keys'),list) or not value['keys']: raise ManifestError('track.keys: expected nonempty array')
    keys=[]
    for key in value['keys']:
        _object(key,{'time','value','ease'},'key')
        v=key['value']; v=tuple(v) if isinstance(v,list) else v
        keys.append(Key(key['time'],v,key.get('ease','smooth')))
    return Track(*keys)


def _animated(cls,spec):
    _object(spec,{f.name for f in fields(cls)},cls.__name__)
    values={name:_track(value) for name,value in spec.items()}
    def at(t):
        return cls(**{name:value(t) if callable(value) else value for name,value in values.items()})
    at(0)
    return at if any(callable(v) for v in values.values()) else at(0)


def _preset(spec,presets):
    spec=dict(spec)
    name=spec.pop('preset_ref',None)
    if name is None: return spec
    if name not in presets: raise ManifestError(f'Unknown preset: {name}')
    base=presets[name]
    if not isinstance(base,dict) or 'preset_ref' in base: raise ManifestError('Presets must be plain objects without recursive references')
    return {**base,**spec}


def compile_episode(manifest,*,base_dir='.',registry=catalog):
    """Compile schema_version=1. Paths are resolved relative to the manifest."""
    try:
        return _compile(manifest,Path(base_dir).resolve(),registry)
    except ManifestError: raise
    except (ValueError,TypeError,KeyError,OSError) as error:
        raise ManifestError(f'Invalid manifest: {error}') from error


def _compile(manifest,base,registry):
    _object(manifest,{'schema_version','video','scenes','audio','presets'},'manifest')
    if type(manifest.get('schema_version')) is not int or manifest['schema_version']!=1:
        raise ManifestError('schema_version must be 1')
    settings=_object(manifest.get('video',{}),{'width','height','fps','background'},'video')
    presets=manifest.get('presets',{})
    if not isinstance(presets,dict): raise ManifestError('presets: expected object')
    scene_specs=manifest.get('scenes')
    if not isinstance(scene_specs,list) or not scene_specs: raise ManifestError('scenes: expected nonempty array')
    scenes=[]
    for index,scene_spec in enumerate(scene_specs):
        context=f'scenes[{index}]'
        spec=_object(scene_spec,{'name','seconds','transition','still','nodes','camera','environment'},context)
        nodes=[]; attachments=[]
        if 'environment' in spec:
            config=dict(spec['environment'])
            config.setdefault('width',settings.get('width',1024)); config.setdefault('height',settings.get('height',576))
            env=Environment(**config); nodes.extend(env.nodes())
        node_specs=spec.get('nodes',[])
        if not isinstance(node_specs,list): raise ManifestError(f'{context}.nodes: expected array')
        for k,node_spec in enumerate(node_specs):
            config=_preset(node_spec,presets)
            _object(config,{'id','type','transform','visible','opacity','z_index','parent','bounds','clip','screen_space','effects',
                'appearance','face','perform','asset','parameters','text','attach'},f'{context}.nodes[{k}]')
            kind=config.get('type','group'); content=None
            bounds=Rect(*config['bounds']) if 'bounds' in config else None
            if kind=='character':
                appearance=Appearance(**config.get('appearance',{}))
                content=Character(appearance,face=_animated(Face,config.get('face',{})))
                if 'perform' in config:
                    perform=_object(config['perform'],{'body','arms','head','gaze'},'perform')
                    channels={name:Action(**value) if isinstance(value,dict) else value for name,value in perform.items() if name!='gaze'}
                    content.perform(**channels,face=content.face,**({'gaze':tuple(perform['gaze'])} if 'gaze' in perform else {}))
            elif kind=='prop':
                asset=registry.get(config['asset']); content=Prop(asset,**config.get('parameters',{}))
            elif kind=='text':
                content=AnimatedText(**config['text']); bounds=bounds or content.bounds
            elif kind!='group': raise ManifestError(f'Unknown node type: {kind}')
            if 'attach' in config:
                if kind!='prop' or config.get('parent') or config.get('screen_space'):
                    raise ManifestError('Attachments require a root world-space prop')
                attachments.append((config['id'],config['attach']))
            effect_specs=config.get('effects',[])
            effects=[]
            for effect in effect_specs:
                _object(effect,{'name','parameters'},'effect')
                effects.append(effects_registry.create(effect['name'],**effect.get('parameters',{})))
            nodes.append(Node(config['id'],content,_animated(Transform,config.get('transform',{})),
                _track(config.get('visible',True)),_track(config.get('opacity',1)),config.get('z_index',0),
                config.get('parent'),bounds,Rect(*config['clip']) if 'clip' in config else None,
                config.get('screen_space',False),tuple(effects),'text' if kind=='text' else kind))
        graph=SceneGraph(nodes,camera=_animated(Camera2D,spec['camera']) if 'camera' in spec else None)
        attachment_ids={id for id,_ in attachments}
        for id,config in attachments:
            _object(config,{'target','anchor','child_anchor','start','release'},'attach')
            target=config['target']
            if target in attachment_ids: raise ManifestError('Attachment targets must be independent nodes')
            node=graph.nodes[id]; target_node=graph.nodes[target]
            # Screen-space and world-space constraints cannot mix.
            root=target_node
            while root.parent: root=graph.nodes[root.parent]
            if root.screen_space or not hasattr(target_node.content,'world_transform'):
                raise ManifestError('Attachment target must be a world-space drawable')
            node.content.transform=node.transform
            node.transform=Transform()
            bound=graph.bind(target)
            bound.local_anchor(config['anchor'],0)
            node.content.local_anchor(config['child_anchor'],0)
            node.content=Attachment(node.content,config['child_anchor'],bound,config['anchor'],
                start=config.get('start',0),release=config.get('release'))
        transition=Transition(**spec['transition']) if spec.get('transition') else None
        scenes.append(Scene(spec.get('name',f'Scene {index+1}'),spec['seconds'],graph,transition,spec.get('still')))
    audio=[]
    for cue in manifest.get('audio',[]):
        cue=_object(cue,{f.name for f in fields(AudioCue)},'audio cue')
        config=dict(cue); path=Path(config['path']); config['path']=path if path.is_absolute() else base/path
        audio.append(AudioCue(**config))
    return Video(scenes,audio=audio,**settings)


def load_manifest(path,*,registry=catalog):
    path=Path(path).resolve()
    def pairs(items):
        result={}
        for key,value in items:
            if key in result: raise ManifestError(f'Duplicate JSON key: {key}')
            result[key]=value
        return result
    try:
        data=json.loads(path.read_text(encoding='utf-8-sig'),object_pairs_hook=pairs,
            parse_constant=lambda value:(_ for _ in ()).throw(ManifestError(f'Nonfinite JSON number: {value}')))
    except (OSError,json.JSONDecodeError) as error:
        raise ManifestError(f'{path}: {error}') from error
    return compile_episode(data,base_dir=path.parent,registry=registry)
