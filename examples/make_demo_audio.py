"""Generate a short, original cue tone; no downloaded audio or services."""
from pathlib import Path
import math
import struct
import wave


def generate(path):
    rate=48000
    count=round(.18*rate)
    samples=[round(11000*math.sin(2*math.pi*660*i/rate)*math.sin(math.pi*i/count)**2)
             for i in range(count)]
    with wave.open(str(path),'wb') as wav:
        wav.setparams((1,2,rate,0,'NONE','not compressed'))
        wav.writeframes(struct.pack('<'+'h'*count,*samples))


if __name__=='__main__':
    generate(Path(__file__).with_name('release.wav'))
