"""Measure frame rendering or full backend exports; write actual timings as JSON."""
import hashlib
import argparse
import json
from pathlib import Path
import platform
from statistics import median
from time import perf_counter

from motionkit2d import __version__, Scene, Video, Node, SceneGraph, Character, Transform, Rect, draw, gpu_info
from motionkit2d.gpu import GPUFrames


def frame_benchmark():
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
    return report


def graph_benchmark():
    """Measure dense bounded nodes independently of encoding."""
    def paint(image,frame):
        draw.rect(draw.draw(image),0,0,4,4,0,'#FFFFFF')
    cases={}
    for count in (10,100,1000):
        nodes=[Node(str(i),paint,transform=Transform((i*17)%316,(i*23)%176),
                    bounds=Rect(0,0,4,4)) for i in range(count)]
        video=Video([Scene('nodes',1,SceneGraph(nodes))],width=320,height=180,fps=1)
        video.frame(0)
        runs=[]; digest=None
        for _ in range(3):
            start=perf_counter(); image=video.frame(0)
            runs.append(perf_counter()-start)
            digest=hashlib.sha256(image.tobytes()).hexdigest()
        cases[str(count)]={'seconds_runs':runs,'median_seconds':median(runs),'sha256':digest}
    return {'version':__version__,'mode':'graph','python':platform.python_version(),
            'platform':platform.platform(),'dimensions':[320,180],'repeats':3,'cases':cases}


def matrix_benchmark(*,include_demo=True,include_long=True,max_nodes=1000):
    """Separate 720p/1080p render-only workloads from real video export."""
    from motionkit2d import AnimatedText
    from motionkit2d.export import render,verify
    import runpy
    try:
        import psutil
        process=psutil.Process()
        rss=lambda:process.memory_info().rss
    except ImportError:
        rss=lambda:None
    cases={}
    def paint(image,frame):
        draw.rect(draw.draw(image),0,0,4,4,0,'#FFFFFF')
    for width,height in ((1280,720),(1920,1080)):
        for count in (10,100,1000):
            if count>max_nodes: continue
            nodes=[Node(str(i),paint,transform=Transform((i*17)%(width-4),(i*23)%(height-4)),
                        bounds=Rect(0,0,4,4)) for i in range(count)]
            video=Video([Scene('dense',1,SceneGraph(nodes))],width=width,height=height,fps=1)
            start=perf_counter();video.frame(0);startup=perf_counter()-start
            runs=[];digest=None
            for _ in range(3):
                start=perf_counter();image=video.frame(0)
                runs.append(perf_counter()-start)
                digest=hashlib.sha256(image.tobytes()).hexdigest()
            cases[f'{width}x{height}/nodes-{count}']={
                'startup_seconds':startup,'seconds_runs':runs,'median_seconds':median(runs),
                'sha256':digest,'rss_bytes_after':rss()}
        text=AnimatedText('Tiếng Việt',x=40,y=30,width=400,height=100,size=36)
        video=Video([Scene('text',1,lambda im,f:text.draw(im,f.t))],
                    width=width,height=height,fps=1)
        video.frame(0);runs=[]
        for _ in range(3):
            start=perf_counter();video.frame(0);runs.append(perf_counter()-start)
        cases[f'{width}x{height}/text']={'seconds_runs':runs,'median_seconds':median(runs),
                                         'rss_bytes_after':rss()}
    details=None
    if include_demo:
        project=Path('examples/interactions.py').resolve()
        video=runpy.run_path(str(project))['VIDEO']
        destination=Path('output/benchmark-media/interactions.mp4')
        details={};start=perf_counter()
        render(video,destination,backend='cpu',encoder='cpu',workers=1,report=details)
        details['verification']=verify(video,destination)
        details['wall_seconds']=perf_counter()-start
        details['rss_bytes_after']=rss()
    long_details=None
    if include_long:
        long_graph=SceneGraph([Node(str(i),paint,transform=Transform(20+i*22,30+i*9),
                                    bounds=Rect(0,0,4,4)) for i in range(10)])
        long_video=Video([Scene('long',60,long_graph)],width=320,height=180,fps=24)
        long_details={};long_path=Path('output/benchmark-media/long.mp4')
        before=rss();start=perf_counter()
        render(long_video,long_path,backend='cpu',encoder='cpu',workers=1,report=long_details)
        long_details['verification']=verify(long_video,long_path)
        long_details['wall_seconds']=perf_counter()-start
        long_details['rss_bytes_before']=before
        long_details['rss_bytes_after']=rss()
    return {'version':__version__,'mode':'matrix','python':platform.python_version(),
            'platform':platform.platform(),'repeats':3,'cases':cases,'export':details,
            'long_export':long_details}


def export_benchmark(project,output):
    """Compare complete exports, including startup/encoder/probe costs."""
    from dataclasses import replace
    import runpy
    import sys
    from motionkit2d import render, verify
    project=project.resolve(); sys.path.insert(0,str(project.parent))
    video=runpy.run_path(str(project))['VIDEO']
    legacy=Video([replace(s,gpu_paint=None) for s in video.scenes],width=video.width,height=video.height,fps=video.fps,background=video.background,audio=video.audio)
    cases=[('cpu',video,'cpu',1),('parallel',video,'cpu',2)]
    info=gpu_info()
    if info['available']: cases.extend([('gpu_upload',legacy,'gpu',1),('gpu_native',video,'gpu',1)])
    results={}
    output.mkdir(parents=True,exist_ok=True)
    for name,film,backend,workers in cases:
        details={}
        path=render(film,output/f'{name}.mp4',backend=backend,encoder='auto',speed='fast',workers=workers,project_path=project,report=details)
        details['verification']=verify(film,path,audio=bool(film.audio))
        results[name]=details
    return {'version':__version__,'mode':'export','gpu_info':info,'cases':results}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode',choices=('frames','graph','matrix','export'),default='frames')
    parser.add_argument('--skip-demo',action='store_true',help='Compare matrix on an older wheel without the new interaction demo')
    parser.add_argument('--skip-long',action='store_true',help='Omit the 60-second export in quick baseline comparisons')
    parser.add_argument('--max-nodes',type=int,choices=(10,100,1000),default=1000)
    parser.add_argument('--project',type=Path,default=Path('examples/gpu_showcase.py'))
    parser.add_argument('--output',type=Path,default=Path('output/benchmark.json'))
    args=parser.parse_args()
    report=(frame_benchmark() if args.mode=='frames' else graph_benchmark() if args.mode=='graph'
            else matrix_benchmark(include_demo=not args.skip_demo,include_long=not args.skip_long,
                                  max_nodes=args.max_nodes) if args.mode=='matrix'
            else export_benchmark(args.project,args.output.parent/'benchmark-media'))
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_bytes((json.dumps(report,indent=2)+'\n').encode('utf-8'))
    print(json.dumps(report,indent=2))


if __name__=='__main__': main()
