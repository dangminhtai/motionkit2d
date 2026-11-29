"""Data-only project resolution, portable manifests and full-timeline preflight."""
import json
import os
from pathlib import Path
import tempfile
from math import isfinite

from .compiler import ManifestError
from .rig import sample


def read_json(path):
    def pairs(items):
        result={}
        for key,value in items:
            if key in result: raise ManifestError(f'Duplicate JSON key: {key}')
            result[key]=value
        return result
    def invalid(value): raise ManifestError(f'Nonfinite JSON number: {value}')
    try: return json.loads(Path(path).read_text(encoding='utf-8-sig'),object_pairs_hook=pairs,parse_constant=invalid)
    except (OSError,json.JSONDecodeError) as error: raise ManifestError(f'{path}: {error}') from error


def resolve_manifest(path,*,_stack=()):
    path=Path(path).resolve()
    if path in _stack or len(_stack)>=32: raise ManifestError('Manifest include cycle/depth limit')
    data=read_json(path)
    if not isinstance(data,dict): raise ManifestError('Manifest must be an object')
    if type(data.get('schema_version')) is not int or data['schema_version']!=1:
        raise ManifestError('schema_version must be integer 1 in every included manifest')
    includes=data.pop('includes',[]); preset_files=data.pop('preset_files',[])
    if not isinstance(includes,list) or not isinstance(preset_files,list): raise ManifestError('includes/preset_files require arrays')
    merged={'schema_version':1,'video':{},'presets':{},'scenes':[],'audio':[]}
    def presets(values):
        if not isinstance(values,dict): raise ManifestError('Preset file must contain a node-config map')
        duplicates=merged['presets'].keys()&values.keys()
        if duplicates: raise ManifestError(f'Duplicate presets: {sorted(duplicates)}')
        merged['presets'].update(values)
    for name in includes:
        if not isinstance(name,str): raise ManifestError('Include path must be a string')
        child=resolve_manifest(path.parent/name,_stack=(*_stack,path))
        # Unknown child fields must not disappear during merge.
        if child.keys()-merged.keys(): raise ManifestError('Unknown included manifest fields')
        if child.get('schema_version')!=1: raise ManifestError('Included schema_version must be 1')
        merged['video'].update(child.get('video',{})); presets(child.get('presets',{}))
        merged['scenes'].extend(child.get('scenes',[])); merged['audio'].extend(child.get('audio',[]))
    for name in preset_files:
        if not isinstance(name,str): raise ManifestError('Preset path must be a string')
        presets(read_json(path.parent/name))
    for cue in data.get('audio',[]):
        if isinstance(cue,dict) and isinstance(cue.get('path'),str): cue['path']=str((path.parent/cue['path']).resolve())
    presets(data.pop('presets',{}))
    merged['video'].update(data.pop('video',{}))
    merged['scenes'].extend(data.pop('scenes',[])); merged['audio'].extend(data.pop('audio',[]))
    # Preserve unknown fields for the compiler to reject.
    merged.update(data)
    return merged


def save_manifest(data,path):
    """Atomic UTF-8 JSON; reject NaN and unserializable runtime callbacks."""
    payload=json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n'
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(dir=path.parent,prefix='.motionkit-',suffix='.json')
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as file: file.write(payload)
        os.replace(name,path)
    finally: Path(name).unlink(missing_ok=True)
    return path


def preflight(video,*,check_audio=True):
    """Sample graph properties at every output frame, without raster rendering."""
    from .scene_graph import SceneGraph
    checked=0
    for scene,length in zip(video.scenes,video.lengths):
        graph=scene.paint
        if not isinstance(graph,SceneGraph): continue
        graph.validate()
        for i in range(length):
            t=i/video.fps; sample(graph.camera,t)
            for node in graph.nodes.values():
                graph.world_transform(node.id,t)
                opacity=sample(node.opacity,t)
                if not isfinite(opacity) or not 0<=opacity<=1: raise ManifestError(f'{node.id}@{t}: invalid opacity')
                if not isinstance(sample(node.visible,t),bool): raise ManifestError(f'{node.id}: visible must be boolean')
                if hasattr(node.content,'world_transform'): node.content.world_transform(t)
                if hasattr(node.content,'pose'): sample(node.content.pose,t)
                if hasattr(node.content,'face'): sample(node.content.face,t)
            checked+=1
    if check_audio:
        from .audio import source_duration
        for cue in video.audio:
            if not Path(cue.path).is_file(): raise ManifestError(f'Missing audio: {cue.path}')
            if source_duration(cue.path)<=cue.source_offset: raise ManifestError(f'Empty audio trim: {cue.path}')
    return {'status':'PASS','scenes':len(video.scenes),'graph_frames_checked':checked,'frame_count':video.frame_count}
