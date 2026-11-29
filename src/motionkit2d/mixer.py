"""Standalone FFmpeg mixer, two-pass loudness mastering and explicit TTS adapters."""
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import wave

from .audio import audio_filters
from .effects import Key, Track


def _ffmpeg(*args):
    binary=shutil.which('ffmpeg')
    if not binary: raise FileNotFoundError('ffmpeg required')
    return subprocess.run([binary,'-hide_banner','-y',*map(str,args)],capture_output=True,check=True)


def _publish(path,writer):
    path=Path(path)
    if path.suffix.lower()!='.wav': raise ValueError('Output must be WAV')
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix='.motionkit-',suffix='.wav',dir=path.parent); os.close(fd)
    temporary=Path(name)
    try:
        writer(temporary)
        with wave.open(str(temporary),'rb') as source:
            if not source.getnframes(): raise ValueError('Empty synthesized/mixed audio')
        os.replace(temporary,path)
    finally: temporary.unlink(missing_ok=True)
    return path


def mix_audio(cues,path,*,seconds,rate=48000):
    cues=tuple(cues)
    if not math.isfinite(seconds) or seconds<=0 or type(rate) is not int or rate<1000: raise ValueError('Invalid mix duration/rate')
    if any(Path(c.path).resolve()==Path(path).resolve() for c in cues): raise ValueError('Cannot overwrite audio source')
    def write(output):
        if not cues:
            _ffmpeg('-v','error','-f','lavfi','-i',f'anullsrc=r={rate}:cl=stereo','-t',seconds,'-c:a','pcm_s16le',output)
        else:
            inputs=[arg for cue in cues for arg in ('-i',str(cue.path))]
            # Video exporter reserves input zero for video; audio-only starts at zero.
            filters=audio_filters(cues,seconds,rate)
            filters=[re.sub(r'\[(\d+):a:0\]',lambda m:f'[{int(m[1])-1}:a:0]',f) for f in filters]
            _ffmpeg('-v','error',*inputs,'-filter_complex',';'.join(filters),'-map','[mix]','-ar',rate,'-c:a','pcm_s16le',output)
    return _publish(path,write)


def loudness(path,*,target_lufs=-16,true_peak=-1,lra=11):
    if not -70<=target_lufs<=-5 or not -9<=true_peak<=0 or not 1<=lra<=50: raise ValueError('Invalid loudness target')
    result=_ffmpeg('-i',path,'-af',f'loudnorm=I={target_lufs}:TP={true_peak}:LRA={lra}:print_format=json','-f','null','-')
    blocks=re.findall(r'\{[^{}]+\}',result.stderr.decode(errors='replace'))
    if not blocks: raise ValueError('FFmpeg did not return loudness measurements')
    data=json.loads(blocks[-1])
    return {k:(float(v) if math.isfinite(float(v)) else None) if k!='normalization_type' else v for k,v in data.items()}


def normalize_audio(source,destination,*,target_lufs=-16,true_peak=-1,lra=11):
    if Path(source).resolve()==Path(destination).resolve(): raise ValueError('Use a separate mastering destination')
    measured=loudness(source,target_lufs=target_lufs,true_peak=true_peak,lra=lra)
    required=('input_i','input_tp','input_lra','input_thresh','target_offset')
    if any(measured[k] is None for k in required): raise ValueError('Cannot normalize silence/nonfinite loudness')
    spec=f'loudnorm=I={target_lufs}:TP={true_peak}:LRA={lra}:linear=true'
    for parameter,key in [('measured_I','input_i'),('measured_TP','input_tp'),('measured_LRA','input_lra'),('measured_thresh','input_thresh'),('offset','target_offset')]:
        spec+=f':{parameter}={measured[key]}'
    return _publish(destination,lambda output:_ffmpeg('-v','error','-i',source,'-af',spec,'-ar',48000,'-c:a','pcm_s16le',output))


class BeatTrack(Track):
    def __init__(self,beat_map,values,*,ease='smooth'):
        values=tuple(values)
        if len(values)!=len(beat_map.times): raise ValueError('One value per beat required')
        super().__init__(*(Key(t,v,ease) for t,v in zip(beat_map.times,values)))


class SpeechSynthesizer:
    """Provider(text, temporary_wav_path, **options) writes PCM WAV.

    No provider selected implicitly and no network call in the engine. Provider
    callbacks may use an SDK, local model, or an OS voice at the caller's choice.
    """
    def __init__(self,provider):
        if not callable(provider): raise TypeError('Explicit TTS provider required')
        self.provider=provider

    def synthesize(self,text,path,**options):
        if not isinstance(text,str) or not text.strip(): raise ValueError('Speech text cannot be empty')
        return _publish(path,lambda output:self.provider(text,output,**options))
