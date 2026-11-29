"""Encoder capability checks and bounded, Windows-safe legacy frame workers."""
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
import multiprocessing
import os
from pathlib import Path
import runpy
import subprocess
import sys


ENCODERS={'cpu':'libx264','nvenc':'h264_nvenc','qsv':'h264_qsv','amf':'h264_amf'}


def encoder_options(codec,quality=18,speed='balanced'):
    if speed not in ('fast','balanced','quality'):
        raise ValueError('speed must be fast, balanced or quality')
    level=('fast','balanced','quality').index(speed)
    if codec=='libx264':
        return ['-c:v',codec,'-preset',('veryfast','medium','slow')[level],'-crf',str(quality)]
    if codec=='h264_nvenc':
        return ['-c:v',codec,'-preset',('p1','p4','p7')[level],'-rc','vbr','-cq',str(max(1,quality)),'-b:v','0']
    if codec=='h264_qsv':
        return ['-c:v',codec,'-preset',('veryfast','medium','veryslow')[level],'-global_quality',str(quality)]
    if codec=='h264_amf':
        return ['-c:v',codec,'-quality',('speed','balanced','quality')[level],'-rc','cqp',
                '-qp_i',str(quality),'-qp_p',str(quality)]
    raise ValueError(f'Unsupported encoder: {codec}')


@lru_cache(maxsize=48)
def probe_encoder(ffmpeg,codec,width,height,fps,speed='balanced'):
    """Actually initialize/encode, rather than trusting ffmpeg -encoders."""
    if codec=='libx264': return {'available':True,'codec':codec}
    cmd=[ffmpeg,'-v','error','-f','lavfi','-i',f'color=c=black:s={width}x{height}:r={fps}',
         '-frames:v','1',*encoder_options(codec,18,speed),'-pix_fmt','yuv420p','-f','null','-']
    try:
        result=subprocess.run(cmd,capture_output=True,timeout=12)
        reason=result.stderr.decode(errors='replace').strip()
        return {'available':result.returncode==0,'codec':codec,**({'reason':reason} if reason else {})}
    except (OSError,subprocess.TimeoutExpired) as error:
        return {'available':False,'codec':codec,'reason':str(error)}


def select_encoder(ffmpeg,requested,width,height,fps,speed):
    if requested not in ('auto',*ENCODERS):
        raise ValueError('encoder must be auto, cpu, nvenc, qsv or amf')
    attempts=[]
    choices=('nvenc','qsv','amf','cpu') if requested=='auto' else (requested,)
    for choice in choices:
        result=probe_encoder(ffmpeg,ENCODERS[choice],width,height,fps,speed)
        attempts.append(result)
        if result['available']: return ENCODERS[choice],attempts
    raise RuntimeError(f'Encoder {requested} is unavailable: {attempts[-1].get("reason", "unknown error")}')


_WORKER_VIDEO=None
_WORKER_RAW=False


def _signature(video):
    return (video.width,video.height,video.fps,video.frame_count,video.starts,video.lengths,
            tuple(scene.name for scene in video.scenes))


def _initialize_worker(project_path,expected,raw):
    global _WORKER_VIDEO,_WORKER_RAW
    project=Path(project_path)
    sys.path.insert(0,str(project.parent))
    if project.suffix.lower()=='.json':
        from .compiler import load_manifest
        _WORKER_VIDEO=load_manifest(project)
    else:
        namespace=runpy.run_path(str(project),run_name='__motionkit_worker_project__')
        _WORKER_VIDEO=namespace.get('VIDEO')
    if _WORKER_VIDEO is None or _signature(_WORKER_VIDEO)!=expected:
        raise ValueError('Worker project VIDEO differs from the video passed to render()')
    _WORKER_RAW=raw


def _render_worker(index):
    image=_WORKER_VIDEO._frame_image(index) if _WORKER_RAW else _WORKER_VIDEO.frame(index)
    return image.tobytes()


def worker_count(requested,video,project_path,*,backend='auto'):
    native=backend!='cpu' and any(scene.gpu_paint is not None for scene in video.scenes)
    if requested=='auto':
        if not project_path or native: return 1
        # Leave memory for project caches, encoder and GPU staging, not only RGB bytes.
        frame_bytes=video.width*video.height*4*4
        budget=max(1,(256*1024*1024)//max(1,frame_bytes*2))
        return max(1,min(4,os.cpu_count() or 1,budget,video.frame_count))
    if type(requested) is not int or requested<1:
        raise ValueError('workers must be a positive integer or auto')
    if requested>1 and not project_path:
        raise ValueError('workers > 1 requires project_path so Windows workers can reload VIDEO')
    if requested>1 and native:
        raise ValueError('Native GPU scenes use one GL context; use workers=1 or auto')
    return min(requested,video.frame_count)


def parallel_frames(video,project_path,workers,*,raw=False):
    """Ordered streaming; never queue an entire video in RAM."""
    context=multiprocessing.get_context('spawn')
    with ProcessPoolExecutor(max_workers=workers,mp_context=context,
            initializer=_initialize_worker,initargs=(str(Path(project_path).resolve()),_signature(video),raw)) as pool:
        pending=deque()
        next_index=0
        # One result per worker, plus at most one replacement per yielded result.
        for _ in range(min(workers,video.frame_count)):
            pending.append(pool.submit(_render_worker,next_index)); next_index+=1
        try:
            while pending:
                result=pending.popleft().result()
                if next_index<video.frame_count:
                    pending.append(pool.submit(_render_worker,next_index)); next_index+=1
                yield result
        finally:
            for future in pending: future.cancel()
