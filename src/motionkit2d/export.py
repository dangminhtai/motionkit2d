"""PNG, storyboard, H.264 export and full-stream validation."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from PIL import Image, ImageDraw
from .draw import font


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
    if audio is not None and Path(audio).resolve()==path.resolve():
        raise ValueError('Audio source and video output must be different files')
    cmd=[_binary('ffmpeg'),'-hide_banner','-loglevel','error','-y','-f','rawvideo',
         '-pix_fmt','rgb24','-s',f'{video.width}x{video.height}','-r',str(video.fps),'-i','pipe:0']
    if audio is None:
        cmd+=['-map','0:v:0','-an']
    else:
        cmd+=['-i',str(audio),'-map','0:v:0','-map','1:a:0','-af','apad',
              '-c:a','aac','-b:a','192k','-t',f'{video.seconds:.9f}']
    cmd+=['-c:v','libx264','-preset','medium','-crf',str(crf),'-pix_fmt','yuv420p',
          '-vf','scale=out_color_matrix=bt709','-colorspace','bt709',
          '-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart']
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.motionkit-',dir=path.parent) as work:
        draft=Path(work)/'encode.mp4'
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
    return path


def save_frame(video,index,path):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    video.frame(index).save(path,format='PNG')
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
