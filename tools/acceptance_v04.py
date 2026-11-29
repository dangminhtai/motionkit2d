"""Run against the selected interpreter's package, test, render and decode demos."""
import json
from pathlib import Path
import subprocess
import sys
import time

import motionkit2d
from motionkit2d import __version__, load_manifest, verify, gpu_info

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output'


def command(args,log):
    process=subprocess.run([sys.executable,*args],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace')
    (OUT/log).write_text(process.stdout+process.stderr,encoding='utf-8')
    if process.returncode: raise RuntimeError(f'{args}: exit {process.returncode}; see output/{log}')
    return process


def main():
    OUT.mkdir(exist_ok=True)
    started=time.perf_counter()
    command(['-m','unittest','discover','-s','tests','-v'],'tests_v04_installed.txt')
    command(['-m','motionkit2d','examples/episode.json','--output','output/episode_v04.mp4',
        '--backend','cpu','--encoder','cpu','--workers','2'],'render_v04.txt')
    command(['-m','motionkit2d','examples/episode.json','--storyboard'],'storyboard_v04.txt')
    command(['-m','motionkit2d','examples/director.py','--output','output/director_v04.mp4',
        '--backend','cpu','--encoder','cpu','--workers','2'],'render_director_v04.txt')
    command(['-m','motionkit2d','examples/director.py','--storyboard'],'storyboard_director_v04.txt')
    command(['-m','motionkit2d','examples/episode.json','--strip','60:72'],'strip_v04.txt')
    import runpy
    director=runpy.run_path(str(ROOT/'examples'/'director.py'))['VIDEO']
    report={'version':__version__,'python':sys.version,'executable':sys.executable,
        'package_path':motionkit2d.__file__,
        'gpu':gpu_info(),'episode':verify(load_manifest(ROOT/'examples'/'episode.json'),OUT/'episode_v04.mp4'),
        'director':verify(director,OUT/'director_v04.mp4'),
        'elapsed_seconds':time.perf_counter()-started,
        'visual_review':'NOT TESTED by script; inspect storyboard and decoded frames separately',
        'audio':'Signal/mix tests in unittest log; demos intentionally silent'}
    (OUT/'acceptance_v04.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))


if __name__=='__main__': main()
