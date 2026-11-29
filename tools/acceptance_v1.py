"""Installed-wheel regression, new demo export/full decode and QC evidence."""
import json
from pathlib import Path
import runpy
import subprocess
import sys

import motionkit2d as mk

ROOT=Path(__file__).resolve().parents[1]


def run(args,log):
    result=subprocess.run([sys.executable,*args],cwd=ROOT,capture_output=True,text=True)
    (ROOT/'output'/log).write_text(result.stdout+result.stderr,encoding='utf-8')
    if result.returncode: raise RuntimeError(f'{args}: see output/{log}')


def main():
    if ROOT/'src' in Path(mk.__file__).parents: raise RuntimeError('Use an installed wheel, without PYTHONPATH=src')
    run(['-m','unittest','discover','-s','tests','-v'],'tests_v1_installed.txt')
    run(['-m','motionkit2d','examples/roadmap.py','--output','output/roadmap_v1.mp4','--backend','cpu','--encoder','cpu','--workers','2'],'render_v1.txt')
    run(['-m','motionkit2d','examples/roadmap.py','--storyboard'],'storyboard_v1.txt')
    video=runpy.run_path(str(ROOT/'examples/roadmap.py'))['VIDEO']
    report={'version':mk.__version__,'package_path':mk.__file__,
        'preflight':mk.preflight(mk.load_manifest(ROOT/'examples/episode.json')),
        'metadata':mk.verify(video,ROOT/'output/roadmap_v1.mp4'),
        'qc':mk.quality_report(video,decoded_path=ROOT/'output/roadmap_v1.mp4')}
    (ROOT/'output/acceptance_v1.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='qc'},indent=2))
    print('QC status:',report['qc']['status'],'(technical preview; see findings)')


if __name__=='__main__': main()
