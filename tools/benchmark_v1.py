"""Reproducible small-scene CPU/GPU frame benchmark; writes measured JSON."""
import hashlib
import json
from pathlib import Path
import platform
from statistics import median
from time import perf_counter

from motionkit2d import __version__, Scene, Video, Node, SceneGraph, Character, Transform, gpu_info
from motionkit2d.gpu import GPUFrames


def main():
    actor=Character(transform=Transform(160,160,.6)).perform(body='walk',arms='wave')
    video=Video([Scene('benchmark',.5,SceneGraph([Node('actor',actor)]))],width=320,height=180,fps=24)
    def measure(callback):
        callback(0)
        runs=[]; digest=None
        for _ in range(3):
            started=perf_counter(); digest=hashlib.sha256()
            for i in range(video.frame_count): digest.update(callback(i))
            runs.append(perf_counter()-started)
        return {'seconds_runs':runs,'median_fps':video.frame_count/median(runs),'sha256':digest.hexdigest()}
    report={'version':__version__,'python':platform.python_version(),'platform':platform.platform(),
        'dimensions':[320,180],'frames':video.frame_count,'repeats':3,
        'cpu':measure(lambda i:video.frame(i).tobytes()),'gpu_info':gpu_info()}
    if report['gpu_info']['available']:
        with GPUFrames(video) as gpu: report['gpu_upload']=measure(gpu.frame)
    path=Path('benchmarks/v1.json'); path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))


if __name__=='__main__': main()
