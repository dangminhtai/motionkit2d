"""End-to-end quality reports with explicit incomplete coverage and CLI gating."""
from dataclasses import asdict
import subprocess
import tempfile

from PIL import Image

from . import draw
from .export import _binary, verify
from .quality import Finding, validate_graph, validate_frames, validate_audio, validate_glyphs, validate_attachment
from .scene_graph import SceneGraph
from .rig import Attachment
from .typography import AnimatedText


def decoded_frames(path,width,height):
    """Bounded-memory full decode. Raise on truncated frames or FFmpeg failure."""
    with tempfile.TemporaryFile() as errors:
        process=subprocess.Popen([_binary('ffmpeg'),'-v','error','-i',str(path),'-an','-f','rawvideo','-pix_fmt','rgb24','pipe:1'],stdout=subprocess.PIPE,stderr=errors)
        try:
            size=width*height*3
            while True:
                payload=bytearray()
                while len(payload)<size:
                    chunk=process.stdout.read(size-len(payload))
                    if not chunk: break
                    payload.extend(chunk)
                if not payload: break
                if len(payload)!=size: raise ValueError('Truncated decoded frame')
                yield Image.frombytes('RGB',(width,height),bytes(payload))
            if process.wait():
                errors.seek(0); raise ValueError(errors.read().decode(errors='replace'))
        finally:
            process.stdout.close()
            if process.poll() is None: process.kill()
            process.wait()


def quality_report(video,*,decoded_path=None,expect_audio=None):
    findings=[]; coverage={}; count=0
    if decoded_path is not None:
        verify(video,decoded_path,audio=bool(video.audio) if expect_audio is None else expect_audio)
        coverage['metadata']='PASS'
        images=decoded_frames(decoded_path,video.width,video.height)
    else:
        coverage['metadata']='NOT TESTED'
        images=(video.frame(i) for i in range(video.frame_count))
    def counted():
        nonlocal count
        for image in images:
            count+=1; yield image
    try: findings.extend(validate_frames(counted(),fps=video.fps))
    finally: images.close()
    coverage['frames']='PASS' if count==video.frame_count else 'FAIL'
    if count!=video.frame_count:
        findings.append(Finding('frame_count','FAIL','error','video',str(video.frame_count),str(count)))
    graph_count=0
    for scene,length in zip(video.scenes,video.lengths):
        graph=scene.paint
        if not isinstance(graph,SceneGraph): continue
        graph_count+=1; times=tuple(sorted({0,(length//2)/video.fps,(length-1)/video.fps}))
        findings.extend(validate_graph(graph,video.width,video.height,times=times))
        for node in graph.nodes.values():
            if isinstance(node.content,Attachment): findings.extend(validate_attachment(node.content,times=times))
            if isinstance(node.content,AnimatedText):
                text=node.content
                findings.append(validate_glyphs(text.content,draw.font(text.size,text.font).path))
    coverage['layout']='PASS' if graph_count==len(video.scenes) else 'NOT TESTED'
    if decoded_path is not None and (bool(video.audio) if expect_audio is None else expect_audio):
        findings.extend(validate_audio(decoded_path)); coverage['audio']='PASS'
    else: coverage['audio']='N/A' if not video.audio else 'NOT TESTED'
    failed=any(f.status=='FAIL' for f in findings) or 'FAIL' in coverage.values()
    incomplete=any(f.status=='NOT TESTED' for f in findings) or 'NOT TESTED' in coverage.values()
    return {'status':'FAIL' if failed else 'INCOMPLETE' if incomplete else 'PASS',
        'frames_checked':count,'coverage':coverage,'findings':[asdict(f) for f in findings],
        'limits':['Layout sampled at scene start/middle/end; masks and glyph shapes are not inferred.',
            'Black/flash/motion checks are pixel heuristics and may flag intentional cuts.',
            'PASS describes implemented technical checks, not artistic acceptance.']}
