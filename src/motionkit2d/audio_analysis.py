"""PCM analysis via FFmpeg. Beat estimates are onset heuristics, not ground truth."""
from dataclasses import dataclass
from math import isfinite
import shutil
import subprocess

import numpy as np


@dataclass(frozen=True)
class BeatMap:
    times: tuple
    bpm: float | None = None

    def nearest(self,time):
        if not self.times: raise ValueError('Beat map is empty')
        return min(self.times,key=lambda value:abs(value-time))

    def phase(self,time):
        if self.bpm is None or self.bpm<=0: raise ValueError('Beat map has no BPM')
        return ((time-(self.times[0] if self.times else 0))*self.bpm/60)%1


def decode_audio(path,*,rate=22050,mono=True):
    if type(rate) is not int or rate<1000: raise ValueError('Invalid sample rate')
    ffmpeg=shutil.which('ffmpeg')
    if not ffmpeg: raise FileNotFoundError('ffmpeg required for audio analysis')
    raw=subprocess.check_output([ffmpeg,'-v','error','-i',str(path),'-vn',*(['-ac','1'] if mono else []),'-ar',str(rate),'-f','f32le','pipe:1'])
    return np.frombuffer(raw,dtype='<f4').copy(),rate


def analyze_samples(samples,rate,*,window=.02,min_interval=.25):
    values=np.asarray(samples,dtype=float)
    if values.ndim!=1 or not len(values) or not np.all(np.isfinite(values)) or rate<=0 or window<=0 or min_interval<=0:
        raise ValueError('Expected nonempty finite mono PCM and positive timing')
    size=max(1,round(rate*window)); count=(len(values)+size-1)//size
    padded=np.pad(values,(0,count*size-len(values))).reshape(count,size)
    rms=np.sqrt(np.mean(padded*padded,axis=1)); onset=np.maximum(0,np.diff(rms,prepend=0))
    threshold=max(float(np.max(onset))*.12,float(np.median(onset)+2*np.std(onset)))
    candidates=[i for i in range(len(onset)) if onset[i]>threshold and onset[i]>=onset[max(0,i-1)] and onset[i]>=onset[min(len(onset)-1,i+1)]]
    selected=[]
    for i in candidates:
        if not selected or (i-selected[-1])*size/rate>=min_interval: selected.append(i)
        elif onset[i]>onset[selected[-1]]: selected[-1]=i
    times=tuple(i*size/rate for i in selected)
    bpm=float(60/np.median(np.diff(times))) if len(times)>=3 else None
    peak=float(np.max(np.abs(values)))
    return {'seconds':len(values)/rate,'peak':peak,'rms':float(np.sqrt(np.mean(values*values))),
        'clipped_samples':int(np.count_nonzero(np.abs(values)>=1)),
        'waveform':rms.tolist(),'window_seconds':size/rate,'beats':BeatMap(times,bpm)}


def analyze_audio(path,**options):
    samples,rate=decode_audio(path)
    return analyze_samples(samples,rate,**options)
