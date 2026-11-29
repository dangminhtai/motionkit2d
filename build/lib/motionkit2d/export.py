"""PNG, storyboard, H.264 export and full-stream validation."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from uuid import uuid4

from PIL import Image, ImageDraw
from .draw import font
from .audio import AudioCue


def _binary(name):
    found=shutil.which(name)
    if not found:
        raise FileNotFoundError(f'{name} is required. Install FFmpeg and add its bin directory to PATH.')
    return found


def render(video, path, *, crf=18, audio=None, progress=None):
    """Stream frames to FFmpeg. An optional soundtrack is padded or trimmed."""
    path=Path(path)
    if path.suffix.lower()!='.mp4':
        raise ValueError('H.264 output must have an .mp4 extension')
    if not 0<=crf<=51:
        raise ValueError('CRF must be between 0 and 51')
    cues=list(video.audio)
    if audio is not None:
        cues.append(AudioCue(audio))
    if any(Path(cue.path).resolve()==path.resolve() for cue in cues):
        raise ValueError('Audio source and video output must be different files')
    cmd=[_binary('ffmpeg'),'-hide_banner','-loglevel','error','-y','-f','rawvideo',
         '-pix_fmt','rgb24','-s',f'{video.width}x{video.height}','-r',str(video.fps),'-i','pipe:0']
    if not cues:
        cmd+=['-map','0:v:0','-an']
    else:
        filters=[]
        for i,cue in enumerate(cues,1):
            cmd+=['-i',str(cue.path)]
            # Sample delay avoids rounding timeline positions to milliseconds.
            delay=round(cue.start*48000)
            filters.append(f'[{i}:a:0]aresample=48000,volume={cue.volume},adelay={delay}S:all=1[a{i}]')
        inputs=''.join(f'[a{i}]' for i in range(1,len(cues)+1))
        filters.append(f'{inputs}amix=inputs={len(cues)}:normalize=0,apad,atrim=duration={video.seconds:.9f}[mix]')
        cmd+=['-filter_complex',';'.join(filters),'-map','0:v:0','-map','[mix]',
              '-c:a','aac','-b:a','192k','-t',f'{video.seconds:.9f}']
    cmd+=['-c:v','libx264','-preset','medium','-crf',str(crf),'-pix_fmt','yuv420p',
          '-vf','scale=out_color_matrix=bt709','-colorspace','bt709',
          '-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart']
    path.parent.mkdir(parents=True,exist_ok=True)
    # A Windows TemporaryDirectory has a private DACL. Moving its child to the
    # output folder preserves that DACL, making the result unreadable to the
    # desktop user when encoding under a different (e.g. sandbox) account.
    # Create the staging file directly in the destination so it inherits the
    # same permissions as ordinary files there; retain atomic publication.
    draft=path.parent/f'.motionkit-{uuid4().hex}.mp4'
    with draft.open('xb'):
        pass
    try:
        with tempfile.TemporaryFile() as errors, subprocess.Popen(
                [*cmd,str(draft)], stdin=subprocess.PIPE,stderr=errors) as encoder:
            try:
                for index in range(video.frame_count):
                    encoder.stdin.write(video.frame(index).tobytes())
                    if progress:
                        progress(index+1,video.frame_count)
                encoder.stdin.close()
                failed=encoder.wait()
            except BrokenPipeError:
                failed=encoder.wait()
            except BaseException:
                encoder.kill()
                raise
            if failed:
                errors.seek(0)
                reason=errors.read().decode(errors='replace').strip()
                raise RuntimeError(f'FFmpeg failed to encode {path.name}\n{reason}')
        draft.replace(path)
    finally:
        draft.unlink(missing_ok=True)
    return path


def save_frame(video,index,path):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    video.frame(index).save(path,format='PNG')
    return path


def frame_strip(video,indices,path,*,columns=5,tile_width=240):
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
        board.paste(video.frame(index).resize((tile_width,h)),(x,y))
        painter.text((x+6,y+h+4),f'f{index} | {index/video.fps:.3f}s',font=font(7,'sans'),fill='white')
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    board.save(path)
    return path


def storyboard(video,path,*,columns=3,tile_width=360):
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
        tile=video.frame(index).resize((tile_width,tile_height),Image.Resampling.LANCZOS)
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
