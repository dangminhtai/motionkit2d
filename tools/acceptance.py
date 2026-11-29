"""Reproducible acceptance using the installed package and public CLI.

Run from repository root with .venv-accept/Scripts/python tools/acceptance.py.
"""
import importlib.metadata
import json
from pathlib import Path
import runpy
import subprocess
import sys
import unittest

import numpy as np
import motionkit2d
from motionkit2d import verify

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output'


def main():
    OUT.mkdir(exist_ok=True)
    package=Path(motionkit2d.__file__).resolve()
    if ROOT/'src' in package.parents:
        raise RuntimeError('Acceptance must use installed wheel, not PYTHONPATH=src')
    suite=unittest.defaultTestLoader.discover(str(ROOT/'tests'))
    with (OUT/'tests_installed.txt').open('w',encoding='utf-8') as log:
        result=unittest.TextTestRunner(stream=log,verbosity=2).run(suite)
    if not result.wasSuccessful():
        raise RuntimeError('Tests failed; see output/tests_installed.txt')
    print(f'Installed wheel tests: {result.testsRun} PASS',flush=True)
    subprocess.run([sys.executable,str(ROOT/'examples/make_demo_audio.py')],check=True)
    sys.path.insert(0,str(ROOT/'examples'))
    from classroom import write_inspection
    report=dict(version=importlib.metadata.version('motionkit2d'),package=str(package),
                tests=result.testsRun,python=sys.version,films={})
    for project in ('loi_hoi_tham','vao_lop','vao_lop_doc'):
        source=ROOT/'examples'/f'{project}.py'
        subprocess.run([sys.executable,'-m','motionkit2d',str(source)],cwd=ROOT,check=True)
        subprocess.run([sys.executable,'-m','motionkit2d',str(source),'--storyboard'],cwd=ROOT,check=True)
        subprocess.run([sys.executable,'-m','motionkit2d',str(source),'--verify'],cwd=ROOT,check=True)
        video=runpy.run_path(str(source))['VIDEO']
        details=verify(video,OUT/f'{project}.mp4',audio=bool(video.audio))
        if hasattr(video,'classroom'):
            write_inspection(video,OUT/project)
            release=video.classroom['cues']['release']
            raw=subprocess.check_output(['ffmpeg','-v','error','-i',str(OUT/f'{project}.mp4'),
                '-vn','-f','f32le','-ac','1','-ar','48000','pipe:1'])
            samples=np.frombuffer(raw,dtype='<f4')
            def rms(a,b):
                return float(np.sqrt(np.mean(samples[round(a*48000):round(b*48000)]**2)))
            signal=dict(start=release,before=rms(release-.3,release-.05),
                        during=rms(release+.04,release+.14),after=rms(release+.25,release+.4))
            assert signal['before']<.001 and signal['during']>.03 and signal['after']<.001,signal
            details['audio_signal']=signal
        report['films'][project]=details
        print(f'{project}: metadata, full decode and audio checks PASS',flush=True)
    (OUT/'acceptance_results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')


if __name__=='__main__':
    main()
