"""Conservative quality diagnostics. Heuristics report findings, not aesthetics."""
from dataclasses import dataclass, asdict
from itertools import combinations

import numpy as np

from .composition import SafeZone, overlaps
from .layout import Rect
from .rig import sample
from .typography import AnimatedText, reading_time


@dataclass(frozen=True)
class Finding:
    check: str
    status: str
    severity: str
    subject: str
    expected: str
    actual: str
    time: float | None = None

    def as_dict(self): return asdict(self)


def validate_graph(graph,width,height,*,times=(0,),safe_zone=SafeZone()):
    """AABB diagnostics; supplied bounds must enclose animated content.

    These checks do not infer content hidden by masks or glyph shapes.
    """
    graph.validate(); findings=[]; safe=safe_zone.rect(width,height)
    for t in times:
        boxes={}
        camera=sample(graph.camera,t)
        for id,node in graph.nodes.items():
            opacity=1; visible=True; current=node
            while current:
                visible=visible and bool(sample(current.visible,t))
                opacity*=sample(current.opacity,t)
                current=graph.nodes.get(current.parent)
            if not visible or opacity<=0: continue
            b=graph.world_bounds(id,t)
            if b is None:
                if node.content is not None: findings.append(Finding('bounds','NOT TESTED','info',id,'Declared bounds','No bounds',t))
                continue
            root=node
            while root.parent: root=graph.nodes[root.parent]
            if camera and not root.screen_space:
                points=[camera.world_to_screen(b.anchor(u,v),width,height) for u,v in ((0,0),(1,0),(0,1),(1,1))]
                xs,ys=zip(*points); b=Rect(min(xs),min(ys),max(xs)-min(xs),max(ys)-min(ys))
            boxes[id]=b
            inside=safe.contains(b.anchor(0,0)) and safe.contains(b.anchor(1,1))
            findings.append(Finding('safe_zone','PASS' if inside else 'FAIL','warning',id,
                'Bounds inside safe zone',str(b),t))
            if isinstance(node.content,AnimatedText):
                text=node.content; required=reading_time(text.content)
                findings.append(Finding('reading_time','PASS' if text.hold>=required else 'FAIL','warning',id,
                    f'Hold >= {required:.3f}s',f'{text.hold:.3f}s',t))
        for a,b in combinations(boxes,2):
            if 'text' in {graph.nodes[a].role,graph.nodes[b].role} and overlaps(boxes[a],boxes[b]):
                # Skip a group and its descendants: these bounds intentionally overlap.
                def ancestor(parent,child):
                    current=graph.nodes[child].parent
                    while current:
                        if current==parent: return True
                        current=graph.nodes[current].parent
                    return False
                if ancestor(a,b) or ancestor(b,a): continue
                findings.append(Finding('text_overlap','FAIL','warning',f'{a}/{b}','No AABB overlap','Overlapping declared bounds',t))
    return findings


def validate_frames(frames,*,fps=30,black_threshold=.01,flash_threshold=.6,motion_threshold=.5):
    """Inspect supplied consecutive frames; flash/motion are pixel heuristics."""
    if fps<=0: raise ValueError('FPS must be positive')
    findings=[]; previous=None; previous_mean=None
    for i,image in enumerate(frames):
        data=np.asarray(image.convert('RGB'),dtype=float)/255
        mean=float(data.mean()); t=i/fps
        if mean<black_threshold:
            findings.append(Finding('black_frame','FAIL','warning',str(i),f'Mean >= {black_threshold}',f'{mean:.5f}',t))
        if previous is not None:
            if data.shape!=previous.shape: raise ValueError('Frame dimensions changed')
            delta=abs(mean-previous_mean)
            if delta>flash_threshold: findings.append(Finding('flash','FAIL','warning',str(i),f'Luminance delta <= {flash_threshold}',f'{delta:.5f}',t))
            motion=float(np.abs(data-previous).mean())
            if motion>motion_threshold: findings.append(Finding('motion_jump','FAIL','warning',str(i),f'Pixel delta <= {motion_threshold}',f'{motion:.5f}',t))
        previous=data; previous_mean=mean
    if previous is None: raise ValueError('No frames supplied')
    return findings


def validate_attachment(attachment,*,times=(0,),tolerance=1e-6):
    from math import hypot
    result=[]
    for t in times:
        if t<attachment.start or (attachment.release is not None and t>attachment.release): continue
        a=attachment.anchor(attachment.child_anchor,t); b=attachment.target.anchor(attachment.target_anchor,t)
        error=hypot(a[0]-b[0],a[1]-b[1])
        result.append(Finding('attachment','PASS' if error<=tolerance else 'FAIL','error',attachment.child_anchor,
            f'Anchor error <= {tolerance}',str(error),t))
    return result


def validate_audio(path):
    from .audio_analysis import decode_audio
    samples,_=decode_audio(path,rate=48000,mono=False)
    if not samples.size: raise ValueError('No decoded audio samples')
    peak=float(np.max(np.abs(samples))); clipped=int(np.count_nonzero(np.abs(samples)>=1))
    return [Finding('audio_clipping','FAIL' if clipped else 'PASS','warning',str(path),
        'No full-scale samples in any channel',f'peak={peak:.6f}; clipped={clipped}')]


def validate_glyphs(content,font_path):
    from unicodedata import normalize
    try: from fontTools.ttLib import TTFont
    except ImportError:
        return Finding('glyphs','NOT TESTED','info',str(font_path),'Font cmap coverage','Install motionkit2d[quality]')
    with TTFont(font_path) as font:
        cmap=font.getBestCmap() or {}
    missing=sorted({char for char in normalize('NFC',content) if not char.isspace() and ord(char) not in cmap})
    return Finding('glyphs','FAIL' if missing else 'PASS','error',str(font_path),'All non-whitespace glyphs present',repr(missing))
