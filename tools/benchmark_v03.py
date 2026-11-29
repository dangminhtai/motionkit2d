"""Comparable end-to-end exports; includes driver/probe/worker startup overhead."""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import runpy
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from motionkit2d import Video, render, verify


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--project',type=Path,default=ROOT/'examples/gpu_showcase.py')
    parser.add_argument('--output',type=Path,default=ROOT/'output/v03')
    args=parser.parse_args()
    project=args.project.resolve()
    sys.path.insert(0,str(project.parent))
    video=runpy.run_path(str(project))['VIDEO']
    legacy=Video([replace(s,gpu_paint=None) for s in video.scenes],width=video.width,
                 height=video.height,fps=video.fps,background=video.background,audio=video.audio)
    cases=[('cpu_x264',video,'cpu','cpu',1),('legacy_gpu_nvenc',legacy,'gpu','nvenc',1),
           ('native_gpu_nvenc',video,'gpu','nvenc',1),('parallel_nvenc',legacy,'cpu','nvenc',2)]
    results={}
    args.output.mkdir(parents=True,exist_ok=True)
    for name,film,backend,encoder,workers in cases:
        report={}
        print(f'Export {name}',flush=True)
        path=render(film,args.output/f'{name}.mp4',backend=backend,encoder=encoder,
                    speed='fast',workers=workers,project_path=project,report=report,
                    progress=lambda i,n:print(f'  {i}/{n}',flush=True) if i%30==0 or i==n else None)
        report['verification']=verify(film,path,audio=bool(film.audio))
        results[name]=report
        print(json.dumps(report,indent=2),flush=True)
        (args.output/'benchmark.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
    baseline=results['cpu_x264']['seconds']
    for result in results.values(): result['relative_to_cpu_x264']=baseline/result['seconds']
    (args.output/'benchmark.json').write_text(json.dumps(results,indent=2),encoding='utf-8')


if __name__=='__main__': main()
