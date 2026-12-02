"""PNG, storyboard, H.264 export and full-stream validation."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from time import perf_counter
from statistics import median
from uuid import uuid4

from PIL import Image, ImageDraw
from .draw import font
from .audio import AudioCue
from .acceleration import encoder_options, select_encoder, worker_count, parallel_frames


def _binary(name):
    found=shutil.which(name)
    if not found:
        raise FileNotFoundError(f'{name} is required. Install FFmpeg and add its bin directory to PATH.')
    return found


def _resize_probe(video,gpu):
    """Compare complete upload/filter/readback against CPU resize, not shader time alone."""
    image=Image.new('RGB',(video.width*2,video.height*2),video.background)
    gpu.from_image(image)  # Warm shader/driver allocation before comparing steady state.
    samples={'cpu':[],'gpu':[]}
    for _ in range(3):
        start=perf_counter()
        image.resize((video.width,video.height),Image.Resampling.LANCZOS).tobytes()
        samples['cpu'].append(perf_counter()-start)
        start=perf_counter()
        gpu.from_image(image)
        samples['gpu'].append(perf_counter()-start)
    return {name:median(values) for name,values in samples.items()}


def render(video, path, *, crf=18, audio=None, progress=None, backend='auto',
           encoder='auto', speed='balanced', workers=1, project_path=None, report=None):
    """Stream frames with optional GPU drawing/downsample and hardware encoding.

    Explicit gpu/nvenc requests fail if unavailable. Auto probes and falls back.
    project_path is required for parallel legacy scenes on Windows and Linux.
    report, when supplied, is a dict populated with actual devices and timings.
    """
    started=perf_counter()
    path=Path(path)
    if video.alpha:
        raise ValueError('MP4/H.264 cannot preserve alpha; use save_png_sequence')
    if video.width%2 or video.height%2:
        raise ValueError('MP4/yuv420p requires even dimensions')
    if path.suffix.lower()!='.mp4':
        raise ValueError('H.264 output must have an .mp4 extension')
    if not 0<=crf<=51:
        raise ValueError('CRF must be between 0 and 51')
    if backend not in ('auto','cpu','gpu'):
        raise ValueError('backend must be auto, cpu or gpu')
    if speed not in ('fast','balanced','quality'):
        raise ValueError('speed must be fast, balanced or quality')
    count=worker_count(workers,video,project_path,backend=backend)
    cues=list(video.audio)
    if audio is not None:
        cues.append(AudioCue(audio))
    if any(Path(cue.path).resolve()==path.resolve() for cue in cues):
        raise ValueError('Audio source and video output must be different files')
    from .audio import audio_filters
    # Resolve source-dependent filters before allocating an optional GL context.
    filters=audio_filters(cues,video.seconds) if cues else []
    ffmpeg=_binary('ffmpeg')
    codec,attempts=select_encoder(ffmpeg,encoder,video.width,video.height,video.fps,speed)
    gpu=None
    gpu_reason=None
    resize_probe=None
    native=any(scene.gpu_paint is not None or getattr(scene.paint,'gpu_native',False)
               for scene in video.scenes)
    if backend=='auto' and count>1:
        gpu_reason='Parallel legacy workers resize on CPU to avoid high-resolution IPC and GPU uploads'
    elif backend!='cpu':
        from .gpu import GPUFrames, GPUUnavailable
        try: gpu=GPUFrames(video)
        except GPUUnavailable as error:
            if backend=='gpu': raise
            gpu_reason=str(error)
        if gpu is not None and backend=='auto' and not native:
            try: resize_probe=_resize_probe(video,gpu)
            except Exception:
                gpu.close()
                raise
            if resize_probe['gpu']>=resize_probe['cpu']*.95:
                gpu.close()
                gpu=None
                gpu_reason='CPU resize measured faster, or GPU benefit was under 5%; hardware encoding remains independent'
    details={'backend':'gpu' if gpu else 'cpu','encoder':codec,'speed':speed,
             'workers':count,'gpu':gpu.device.info if gpu else None,
             'gpu_fallback':gpu_reason,'resize_probe_seconds':resize_probe,'encoder_probes':attempts,
             'native_gpu_scenes':sum(scene.gpu_paint is not None or getattr(scene.paint,'gpu_native',False)
                                      for scene in video.scenes) if gpu else 0}
    if report is not None: report.update(details)
    if gpu is not None:
        gpu.native_scene_paints=0
        gpu.raster_scene_uploads=0
    cmd=[ffmpeg,'-hide_banner','-loglevel','error','-y','-f','rawvideo',
         '-pix_fmt','rgb24','-s',f'{video.width}x{video.height}','-r',str(video.fps),'-i','pipe:0']
    if not cues:
        cmd+=['-map','0:v:0','-an']
    else:
        for cue in cues:
            cmd+=['-i',str(cue.path)]
        cmd+=['-filter_complex',';'.join(filters),'-map','0:v:0','-map','[mix]',
              '-c:a','aac','-b:a','192k','-t',f'{video.seconds:.9f}',
              '-shortest']
    cmd+=[*encoder_options(codec,crf,speed),'-pix_fmt','yuv420p',
          '-vf','scale=out_color_matrix=bt709','-colorspace','bt709',
          '-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart']
    frame_source=None
    try:
        path.parent.mkdir(parents=True,exist_ok=True)
        if count>1:
            frame_source=parallel_frames(video,project_path,count,raw=bool(gpu))
        else:
            frame_source=(gpu.frame(i) if gpu else video.frame(i).tobytes() for i in range(video.frame_count))
        output=_stream(video,path,cmd,frame_source,gpu if count>1 else None,progress,report,started)
        if report is not None and gpu is not None:
            report.update(gpu_native_scene_paints=gpu.native_scene_paints,
                          gpu_raster_scene_uploads=gpu.raster_scene_uploads,
                          gpu_scene_fallback=('CPU raster/upload for unsupported scene content'
                                              if gpu.raster_scene_uploads else None))
        return output
    finally:
        if frame_source is not None: frame_source.close()
        if gpu is not None: gpu.close()


def save_png_sequence(video,path):
    """Write all frames as numbered PNGs; retain RGBA when video.alpha is true."""
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists(): raise FileExistsError(path)
    draft=Path(tempfile.mkdtemp(prefix='.motionkit-frames-',dir=path.parent))
    try:
        digits=max(4,len(str(video.frame_count-1)))
        for index in range(video.frame_count):
            video.frame(index).save(draft/f'{index:0{digits}d}.png',format='PNG')
        draft.replace(path)
    finally:
        if draft.exists(): shutil.rmtree(draft)
    return path


def render_alpha(video,path):
    """Encode RGBA frames as VP9 WebM; requires an alpha-capable VP9 decoder."""
    path=Path(path)
    if not video.alpha or path.suffix.lower()!='.webm':
        raise ValueError('VP9 alpha requires Video(alpha=True) and a .webm path')
    if video.width%2 or video.height%2:
        raise ValueError('VP9/yuva420p requires even dimensions')
    path.parent.mkdir(parents=True,exist_ok=True)
    ffmpeg=_binary('ffmpeg')
    command=[ffmpeg,'-hide_banner','-loglevel','error','-y','-f','rawvideo',
             '-pix_fmt','rgba','-s',f'{video.width}x{video.height}',
             '-r',str(video.fps),'-i','pipe:0']
    cues=list(video.audio)
    if any(Path(cue.path).resolve()==path.resolve() for cue in cues):
        raise ValueError('Audio source and video output must be different files')
    if cues:
        from .audio import audio_filters
        filters=audio_filters(cues,video.seconds)
        for cue in cues: command+=['-i',str(cue.path)]
        command+=['-filter_complex',';'.join(filters),'-map','0:v:0',
                  '-map','[mix]','-c:a','libopus','-b:a','192k',
                  '-t',f'{video.seconds:.9f}','-shortest']
    else: command+=['-map','0:v:0','-an']
    command+=['-c:v','libvpx-vp9',
             '-pix_fmt','yuva420p','-auto-alt-ref','0','-b:v','0',
             '-crf','18','-f','webm']
    return _stream(video,path,command,
                   (video.frame(i).tobytes() for i in range(video.frame_count)),
                   None,None,None,perf_counter())


def verify_alpha(video,path,*,tolerance=8):
    """Decode every VP9 frame with libvpx and compare its alpha to the source."""
    import numpy as np
    if not video.alpha: raise ValueError('Alpha verification requires Video(alpha=True)')
    info=json.loads(subprocess.check_output([_binary('ffprobe'),'-v','error',
        '-count_frames','-show_streams','-of','json',str(path)]))
    tracks=info['streams']
    videos=[item for item in tracks if item.get('codec_type')=='video']
    sounds=[item for item in tracks if item.get('codec_type')=='audio']
    if (len(videos)!=1 or len(sounds)!=int(bool(video.audio)) or len(tracks)!=1+len(sounds)
        or videos[0].get('codec_name')!='vp9' or videos[0].get('nb_read_frames')!=str(video.frame_count)):
        raise ValueError('Unexpected VP9 stream or frame count')
    command=[_binary('ffmpeg'),'-v','error','-xerror','-c:v','libvpx-vp9',
             '-i',str(path),'-f','rawvideo','-pix_fmt','rgba','pipe:1']
    size=video.width*video.height*4
    with subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE) as decoder:
        for index in range(video.frame_count):
            data=decoder.stdout.read(size)
            if len(data)!=size:
                decoder.kill(); raise ValueError(f'VP9 alpha decode stopped at frame {index}')
            observed=np.frombuffer(data,dtype=np.uint8).reshape(-1,4)[:,3].astype(np.int16)
            expected=np.asarray(video.frame(index),dtype=np.uint8).reshape(-1,4)[:,3].astype(np.int16)
            if np.max(np.abs(observed-expected))>tolerance:
                decoder.kill(); raise ValueError(f'VP9 alpha differs at frame {index}')
        if decoder.stdout.read(1) or decoder.wait()!=0:
            raise ValueError('Unexpected VP9 decode output')
    if sounds:
        subprocess.run([_binary('ffmpeg'),'-v','error','-xerror','-i',str(path),
                        '-map','0:a:0','-f','null','-'],check=True)
    return {'codec':'vp9','frames':video.frame_count,'alpha_decode':'ok',
            'audio_streams':len(sounds),'tolerance':tolerance}


def _stream(video,path,cmd,frames,gpu,progress,report,started):
    # A Windows TemporaryDirectory has a private DACL. Moving its child to the
    # output folder preserves that DACL, making the result unreadable to the
    # desktop user when encoding under a different (e.g. sandbox) account.
    # Create the staging file directly in the destination so it inherits the
    # same permissions as ordinary files there; retain atomic publication.
    draft=path.parent/f'.motionkit-{uuid4().hex}{path.suffix}'
    with draft.open('xb'):
        pass
    try:
        with tempfile.TemporaryFile() as errors, subprocess.Popen(
                [*cmd,str(draft)], stdin=subprocess.PIPE,stderr=errors) as encoder:
            try:
                for index,data in enumerate(frames):
                    if gpu:
                        image=Image.frombytes('RGB',(video.width*2,video.height*2),data)
                        data=gpu.from_image(image)
                    encoder.stdin.write(data)
                    if progress:
                        progress(index+1,video.frame_count)
                encoder.stdin.close()
                failed=encoder.wait(timeout=max(60,video.seconds*4))
            except BrokenPipeError:
                failed=encoder.wait(timeout=max(60,video.seconds*4))
            except subprocess.TimeoutExpired as error:
                encoder.kill()
                encoder.wait()
                errors.seek(0)
                reason=errors.read().decode(errors='replace').strip()
                raise RuntimeError(f'FFmpeg did not finish after its input closed: {reason}') from error
            except BaseException:
                encoder.kill()
                encoder.wait()
                raise
            if failed:
                errors.seek(0)
                reason=errors.read().decode(errors='replace').strip()
                raise RuntimeError(f'FFmpeg failed to encode {path.name}\n{reason}')
        draft.replace(path)
        if report is not None:
            seconds=perf_counter()-started
            report.update(seconds=seconds,frames=video.frame_count,fps=video.frame_count/seconds)
    finally:
        draft.unlink(missing_ok=True)
    return path


def save_frame(video,index,path,*,backend='cpu'):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    video.frame(index,backend=backend).save(path,format='PNG')
    return path


def frame_strip(video,indices,path,*,columns=5,tile_width=240,backend='cpu'):
    """Captioned arbitrary frames, including consecutive release frames."""
    indices=tuple(indices)
    if not indices or columns<1 or tile_width<40:
        raise ValueError('Frame strip needs indices, columns >= 1 and tile_width >= 40')
    columns=min(columns,len(indices))
    h=round(tile_width*video.height/video.width)
    board=Image.new('RGB',(columns*tile_width,((len(indices)+columns-1)//columns)*(h+28)),'#15232C')
    painter=ImageDraw.Draw(board)
    for i,index in enumerate(indices):
        x,y=(i%columns)*tile_width,(i//columns)*(h+28)
        board.paste(video.frame(index,backend=backend).resize((tile_width,h)),(x,y))
        painter.text((x+6,y+h+4),f'f{index} | {index/video.fps:.3f}s',font=font(7,'sans'),fill='white')
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    board.save(path)
    return path


def storyboard(video,path,*,columns=3,tile_width=360,backend='cpu'):
    """Save one captioned thumbnail per scene."""
    if columns<1 or tile_width<120:
        raise ValueError('Storyboard requires positive columns and tile_width >= 120')
    items=list(video.stills())
    columns=min(columns,len(items))
    rows=(len(items)+columns-1)//columns
    margin,gap,caption=20,14,30
    tile_height=max(1,round(tile_width*video.height/video.width))
    width=2*margin+columns*tile_width+(columns-1)*gap
    height=2*margin+rows*(tile_height+caption)+(rows-1)*gap
    board=Image.new('RGB',(width,height),'#101713')
    d=ImageDraw.Draw(board)
    face=font(7,'sans')
    for i,(index,name) in enumerate(items):
        x=margin+(i%columns)*(tile_width+gap)
        y=margin+(i//columns)*(tile_height+caption+gap)
        tile=video.frame(index,backend=backend).resize((tile_width,tile_height),Image.Resampling.LANCZOS)
        board.paste(tile,(x,y))
        label=f'{index/video.fps:05.2f}s  ·  {name}'
        if face.getlength(label)>tile_width:
            while face.getlength(label+'…')>tile_width:
                label=label[:-1]
            label=label.rstrip()+'…'
        d.text((x,y+tile_height+6),label,font=face,fill='#ECEAE3')
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    board.save(path,format='PNG')
    return path


def verify(video,path,*,audio=False):
    """Check frame count, format and full stream decode against a Video."""
    info=json.loads(subprocess.check_output([_binary('ffprobe'),'-v','error',
        '-count_frames','-show_streams','-show_format','-of','json',str(path)]))
    tracks=info['streams']
    pictures=[track for track in tracks if track['codec_type']=='video']
    sounds=[track for track in tracks if track['codec_type']=='audio']
    if len(pictures)!=1 or len(sounds)!=int(audio) or len(tracks)!=1+int(audio):
        raise ValueError('Unexpected video/audio stream count')
    track=pictures[0]
    expected={'width':video.width,'height':video.height,'avg_frame_rate':f'{video.fps}/1',
              'nb_read_frames':str(video.frame_count),'codec_name':'h264','pix_fmt':'yuv420p'}
    observed={key:track.get(key) for key in expected}
    duration=float(track['duration'])
    if observed!=expected or abs(duration-video.seconds)>.00001:
        raise ValueError(f'MP4 does not match the project: {observed}, {duration}s')
    subprocess.run([_binary('ffmpeg'),'-v','error','-xerror','-i',str(path),
                    '-map','0','-f','null','-'],check=True)
    return {**observed,'seconds':duration,'audio_streams':len(sounds),'decode':'ok'}
