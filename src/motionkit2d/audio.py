"""Audio sources positioned in seconds on the output video timeline."""
from dataclasses import dataclass
from math import isfinite
from pathlib import Path


@dataclass(frozen=True)
class AudioCue:
    path: str | Path
    start: float = 0
    volume: float = 1
    source_offset: float = 0
    duration: float | None = None
    fade_in: float = 0
    fade_out: float = 0
    loop: bool = False
    kind: str = 'sfx'
    envelope: tuple = ()  # (local seconds, gain), linearly interpolated
    ducking: float = 1  # BGM multiplier while a voice cue is active

    def __post_init__(self):
        if any(not isfinite(v) or v<0 for v in (self.start,self.volume,self.source_offset,self.fade_in,self.fade_out,self.ducking)):
            raise ValueError('Audio start and volume must be finite and nonnegative')
        if self.duration is not None and (not isfinite(self.duration) or self.duration<=0):
            raise ValueError('Audio duration must be positive')
        if self.kind not in {'bgm','sfx','voice'} or self.ducking>1 or type(self.loop) is not bool:
            raise ValueError('Invalid audio kind, loop or ducking gain')
        previous=-1
        for time,gain in self.envelope:
            if not isfinite(time) or not isfinite(gain) or time<0 or gain<0 or time<=previous:
                raise ValueError('Envelope requires increasing nonnegative times and gains')
            previous=time


def source_duration(path):
    import json
    import shutil
    import subprocess
    ffprobe=shutil.which('ffprobe')
    if not ffprobe: raise FileNotFoundError('ffprobe required for audio duration')
    result=subprocess.check_output([ffprobe,'-v','error','-show_entries','format=duration','-of','json',str(path)])
    return float(json.loads(result)['format']['duration'])


def cue_length(cue,seconds):
    available=max(0,seconds-cue.start)
    if cue.loop: return available
    source=max(0,source_duration(cue.path)-cue.source_offset)
    length=min(cue.duration,source) if cue.duration is not None else source
    return min(available,length)


def audio_filters(cues,seconds,rate=48000):
    """FFmpeg filter graph; cue envelopes use local track time before delay."""
    filters=[]
    voices=[(cue.start,cue.start+cue_length(cue,seconds)) for cue in cues if cue.kind=='voice']
    for i,cue in enumerate(cues,1):
        operations=[f'aresample={rate}',f'atrim=start={cue.source_offset}'+(f':duration={cue.duration}' if cue.duration is not None else ''),'asetpts=PTS-STARTPTS']
        length=None
        if cue.loop:
            source=max(0,source_duration(cue.path)-cue.source_offset)
            segment=min(source,cue.duration) if cue.duration is not None else source
            if segment<=0: raise ValueError('Cannot loop an empty audio segment')
            operations.append(f'aloop=loop=-1:size={max(1,round(segment*rate))}')
        if cue.fade_out or cue.loop or (cue.kind=='bgm' and cue.ducking<1):
            length=cue_length(cue,seconds)
            operations.append(f'atrim=duration={length:.9f}')
        if cue.fade_in: operations.append(f'afade=t=in:st=0:d={cue.fade_in}')
        if cue.fade_out and length:
            fade=min(length,cue.fade_out)
            operations.append(f'afade=t=out:st={length-fade:.9f}:d={fade:.9f}')
        expression=str(cue.volume)
        if cue.envelope:
            points=cue.envelope
            env=str(points[-1][1])
            for (a,ga),(b,gb) in reversed(list(zip(points,points[1:]))):
                env=f'if(lt(t,{b}),{ga}+({gb-ga})*(t-{a})/{b-a},{env})'
            env=f'if(lt(t,{points[0][0]}),{points[0][1]},{env})'
            expression+=f'*({env})'
        if cue.kind=='bgm' and cue.ducking<1:
            active='+'.join(f'(gte(t,{start-cue.start})*lt(t,{end-cue.start}))' for start,end in voices)
            if active: expression+=f'*if(gt({active},0),{cue.ducking},1)'
        operations.extend([f"volume='{expression}':eval=frame",f'adelay={round(cue.start*rate)}S:all=1'])
        filters.append(f'[{i}:a:0]'+','.join(operations)+f'[a{i}]')
    # A finite silent bed gives the mix the exact timeline duration. An
    # unbounded apad source can keep some FFmpeg builds alive after video EOF.
    filters.append(f'anullsrc=r={rate}:cl=stereo:d={seconds:.9f}[silence]')
    inputs=''.join(f'[a{i}]' for i in range(1,len(cues)+1))+'[silence]'
    filters.append(f'{inputs}amix=inputs={len(cues)+1}:duration=longest:normalize=0,'
                   f'atrim=duration={seconds:.9f}[mix]')
    return filters
