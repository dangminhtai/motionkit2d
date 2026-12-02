"""Installed-wheel regression, new demo export/full decode and QC evidence."""
import json
import argparse
import re
import platform
import hashlib
from io import BytesIO
from pathlib import Path
import runpy
import subprocess
import sys

import motionkit2d as mk
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output'


def run(args,log):
    result=subprocess.run([sys.executable,*args],cwd=ROOT,capture_output=True,text=True)
    (OUT/log).write_bytes((result.stdout+result.stderr).replace('\r\n','\n').encode('utf-8'))
    if result.returncode: raise RuntimeError(f'{args}: see {OUT/log}')
    return result


def classroom_checks():
    """Optional longer acceptance retained from the classroom tool."""
    import numpy as np
    run(['examples/make_demo_audio.py'],'audio.txt')
    sys.path.insert(0,str(ROOT/'examples'))
    from classroom import write_inspection
    films={}
    for name in ('loi_hoi_tham','vao_lop','vao_lop_doc'):
        source=ROOT/'examples'/f'{name}.py'; output=OUT/f'{name}.mp4'
        run(['-m','motionkit2d',str(source),'--output',str(output),'--backend','cpu','--encoder','cpu'],f'{name}.txt')
        video=runpy.run_path(str(source))['VIDEO']
        details=mk.verify(video,output,audio=bool(video.audio))
        if hasattr(video,'classroom'):
            write_inspection(video,OUT/name)
            release=video.classroom['cues']['release']
            raw=subprocess.check_output(['ffmpeg','-v','error','-i',str(output),'-vn','-f','f32le','-ac','1','-ar','48000','pipe:1'])
            samples=np.frombuffer(raw,dtype='<f4')
            def rms(a,b): return float(np.sqrt(np.mean(samples[round(a*48000):round(b*48000)]**2)))
            signal={'start':release,'before':rms(release-.3,release-.05),'during':rms(release+.04,release+.14),'after':rms(release+.25,release+.4)}
            if not (signal['before']<.001 and signal['during']>.03 and signal['after']<.001):
                raise ValueError(f'{name}: unexpected release audio {signal}')
            details['audio_signal']=signal
        films[name]=details
    return films


def main():
    global OUT
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=OUT)
    parser.add_argument('--extended',action='store_true',help='Also render classroom demos and verify release audio')
    args=parser.parse_args()
    OUT=args.output.resolve(); OUT.mkdir(parents=True,exist_ok=True)
    if ROOT/'src' in Path(mk.__file__).parents: raise RuntimeError('Use an installed wheel, without PYTHONPATH=src')
    tests=run(['-m','unittest','discover','-s','tests','-v'],'tests.txt')
    output=OUT/'animation.mp4'
    run(['-m','motionkit2d','examples/animation.py','--output',str(output),'--backend','cpu','--encoder','cpu','--workers','2'],'render.txt')
    run(['-m','motionkit2d','examples/animation.py','--storyboard','--output',str(OUT/'storyboard.png')],'storyboard.txt')
    video=runpy.run_path(str(ROOT/'examples/animation.py'))['VIDEO']
    integrated_source=ROOT/'examples/integrated.py'
    integrated_output=OUT/'integrated.mp4'
    run(['-m','motionkit2d',str(integrated_source),'--output',str(integrated_output),
         '--backend','cpu','--encoder','cpu'],'integrated.txt')
    integrated_video=runpy.run_path(str(integrated_source))['VIDEO']
    from motionkit2d.preview import _render as preview_frame
    metadata,png=preview_frame(str(integrated_source),6,'cpu',True)
    expected=integrated_video.frame(6)
    if metadata.get('error') or png is None or Image.open(BytesIO(png)).tobytes()!=expected.tobytes():
        raise RuntimeError('Integrated preview differs from the export renderer')
    integrated={'video':mk.verify(integrated_video,integrated_output),
                'preview_frame_sha256':hashlib.sha256(expected.tobytes()).hexdigest(),
                'camera':integrated_video.scenes[0].paint.camera is not None,
                'choreography':any(isinstance(node.content,mk.Choreography)
                                    for node in integrated_video.scenes[0].paint.nodes.values()),
                'reviewed_word_timing':any(isinstance(node.content,mk.AnimatedText)
                                            and node.content.word_timings
                                            for node in integrated_video.scenes[0].paint.nodes.values())}
    if not all(integrated[key] for key in ('camera','choreography','reviewed_word_timing')):
        raise RuntimeError('Integrated example lacks a declared roadmap feature')
    summary=tests.stdout+tests.stderr
    report={'version':mk.__version__,'package_path':'<installed-wheel>/motionkit2d/__init__.py',
        'environment':{'python':platform.python_version(),'platform':platform.platform(),'gpu':mk.gpu_info()},
        'test_sources_encoding':'UTF-8/LF',
        'test_sources_sha256':{p.name:hashlib.sha256(p.read_bytes().replace(b'\r\n',b'\n')).hexdigest() for p in sorted((ROOT/'tests').glob('test_*.py'))},
        'tests':{'status':'PASS','count':int(re.search(r'Ran (\d+) tests',summary)[1]),
                 'skips_reported':int(re.search(r'skipped=(\d+)',summary)[1]) if 'skipped=' in summary else 0},
        'preflight':mk.preflight(mk.load_manifest(ROOT/'examples/episode.json')),
        'metadata':mk.verify(video,output),
        'integration':integrated,
        'qc':mk.quality_report(video,decoded_path=output),
        'scope':'Installed library tested against the current checkout; not a CI attestation.'}
    if args.extended: report['classroom']=classroom_checks()
    (OUT/'report.json').write_bytes((json.dumps(report,indent=2)+'\n').encode('utf-8'))
    if report['qc']['status']!='PASS': raise RuntimeError('Demo QC failed; inspect report and declared bounds')
    print(json.dumps({k:v for k,v in report.items() if k!='qc'},indent=2))
    print('QC status:',report['qc']['status'],'(technical preview; see findings)')


if __name__=='__main__': main()
