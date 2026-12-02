"""Animated text, word timings and reading-time estimates, normalized to NFC."""
from dataclasses import dataclass
import json
import re
from math import ceil, isfinite
from pathlib import Path
from unicodedata import normalize, combining

from PIL import Image

from . import draw
from .effects import curve, sprite
from .layout import text_block, Rect


def reading_time(content,*,words_per_minute=180,minimum=1):
    if words_per_minute<=0 or minimum<0: raise ValueError('Invalid reading rate')
    return max(minimum,len(content.split())*60/words_per_minute)


def _clusters(content):
    result=[]
    for char in normalize('NFC',content):
        if combining(char) and result: result[-1]+=char
        else: result.append(char)
    return result


@dataclass(frozen=True)
class Subtitle:
    content: str
    start: float
    end: float


@dataclass(frozen=True)
class WordTiming:
    """Word interval in seconds relative to the text start, with origin label."""
    text: str
    start: float
    end: float
    source: str = 'provided'

    def __post_init__(self):
        if not isinstance(self.text,str) or not self.text.strip():
            raise ValueError('Word timing needs text')
        if not all(isfinite(v) for v in (self.start,self.end)) or self.start<0 or self.end<=self.start:
            raise ValueError('Word timing needs a finite positive interval')
        if self.source not in {'provided','reviewed','whisper','tts','estimated'}:
            raise ValueError('Unknown word timing source')
        object.__setattr__(self,'text',normalize('NFC',self.text))


def load_word_timings(path):
    """Load reviewed word intervals from a JSON list of text/start/end records."""
    records=json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(records,list) or not records:
        raise ValueError('Word timing file must contain a nonempty list')
    if any(not isinstance(record,dict) or
           not {'text','start','end'}<=set(record) or
           set(record)-{'text','start','end','source'} for record in records):
        raise ValueError('Each word timing needs text, start, end and optional source')
    return tuple(WordTiming(**record) for record in records)


class WhisperWordAligner:
    """Optional ASR word timestamps; reject audio/transcript mismatches."""
    def __init__(self,*,model='base',language=None,device='cpu'):
        self.model,self.language,self.device=model,language,device

    def align(self,audio,transcript):
        if not Path(audio).is_file(): raise FileNotFoundError(audio)
        try: import whisper
        except ImportError as error:
            raise ImportError('Install motionkit2d[speech] for Whisper alignment') from error
        words=normalize('NFC',transcript).split()
        if not words: raise ValueError('Transcript must contain words')
        model=whisper.load_model(self.model,device=self.device)
        result=model.transcribe(str(audio),language=self.language,
                                word_timestamps=True,fp16=self.device!='cpu',temperature=0)
        detected=[word for segment in result['segments'] for word in segment.get('words',())]
        clean=lambda value:re.sub(r'[^\w]+','',normalize('NFC',value).casefold())
        if len(detected)!=len(words) or any(clean(a['word'])!=clean(b) for a,b in zip(detected,words)):
            raise ValueError('Whisper recognition differs from the supplied transcript; review timestamps manually')
        return tuple(WordTiming(word,float(item['start']),float(item['end']),'whisper')
                     for word,item in zip(words,detected))


def subtitle_timing(content,*,start=0,words_per_minute=180,words_per_line=7):
    if type(words_per_line) is not int or words_per_line<=0 or words_per_minute<=0 or start<0:
        raise ValueError('Invalid subtitle timing')
    words=normalize('NFC',content).split(); result=[]; cursor=start
    for i in range(0,len(words),words_per_line):
        text=' '.join(words[i:i+words_per_line]); duration=reading_time(text,words_per_minute=words_per_minute)
        result.append(Subtitle(text,cursor,cursor+duration)); cursor+=duration
    return tuple(result)


@dataclass(frozen=True)
class AnimatedText:
    content: str
    preset: str = 'fade'
    font: str = 'sans'
    color: str = '#ECEAE3'
    enter: float = .2
    hold: float = 2
    exit: float = .3
    start: float = 0
    x: float = 0
    y: float = 0
    width: float = 600
    height: float = 180
    size: int = 36
    min_size: int = 12
    highlight: str = '#F9C54C'
    stroke: int = 0
    stroke_color: str = '#172033'
    word_timings: tuple[WordTiming,...] | None = None

    def __post_init__(self):
        if self.preset not in {'fade','typewriter','word','karaoke','kinetic_slam','ghost_echo'}:
            raise ValueError('Unknown text preset')
        if not all(isfinite(v) and v>=0 for v in (self.enter,self.hold,self.exit,self.start,self.stroke)) or self.duration<=0:
            raise ValueError('Invalid text timing/stroke')
        if self.word_timings is not None:
            timings=tuple(self.word_timings)
            words=normalize('NFC',self.content).split()
            if (len(timings)!=len(words) or any(not isinstance(item,WordTiming) for item in timings)
                or [item.text for item in timings]!=words
                or any(a.end>b.start for a,b in zip(timings,timings[1:]))
                or any(item.end>self.duration for item in timings)):
                raise ValueError('Word timings must match content and fit without overlap')
            object.__setattr__(self,'word_timings',timings)
        self.block()  # Reject overflow before rendering.

    @property
    def duration(self): return self.enter+self.hold+self.exit
    @property
    def bounds(self): return Rect(self.x,self.y,self.width,self.height)

    def block(self):
        return text_block(normalize('NFC',self.content),self.width,self.height,size=self.size,min_size=self.min_size,style=self.font)

    def draw(self,image,t):
        elapsed=t-self.start
        if elapsed<0 or elapsed>=self.duration: return
        entrance=1 if self.enter==0 else curve(elapsed/self.enter)
        leave=1 if self.exit==0 else curve((self.duration-elapsed)/self.exit)
        block=self.block(); content=normalize('NFC',self.content)
        laid_out='\n'.join(block.lines)
        if self.preset=='typewriter':
            clusters=_clusters(laid_out); visible=''.join(clusters[:ceil(len(clusters)*entrance)])
        elif self.preset=='word':
            import re
            tokens=list(re.finditer(r'\S+',laid_out))
            count=ceil(len(tokens)*entrance)
            visible=laid_out[:tokens[count-1].end()] if count else ''
        else: visible=laid_out
        # Keep the final layout; reveal prefixes inside each existing line.
        art=Image.new('RGBA',image.size)
        d=draw.draw(art); word_index=0
        visible_lines=visible.split('\n')
        words=content.split()
        if self.word_timings is not None:
            active=sum(item.start<=elapsed for item in self.word_timings)-1
        else:
            active=min(max(0,len(words)-1),int(max(0,elapsed-self.enter)/max(.001,self.hold)*len(words)))
        face=draw.font(block.size,self.font)
        for row,line in enumerate(block.lines):
            shown=(visible_lines[row] if row<len(visible_lines) else '') if self.preset in {'typewriter','word'} else line
            x=self.x*draw.S; y=(self.y+row*block.line_height)*draw.S
            if self.preset=='karaoke':
                for word in line.split():
                    d.text((round(x),round(y)),word,font=face,fill=self.highlight if word_index<=active else self.color,
                        anchor='lt',stroke_width=round(self.stroke*draw.S),stroke_fill=self.stroke_color)
                    x+=face.getlength(word+' '); word_index+=1
            else:
                d.text((round(x),round(y)),shown,font=face,fill=self.color,anchor='lt',
                    stroke_width=round(self.stroke*draw.S),stroke_fill=self.stroke_color)
        opacity=leave*(1 if self.preset in {'typewriter','word'} else entrance)
        if self.preset=='kinetic_slam':
            factor=1.7-.7*curve(entrance,'back')
            sprite(image,art,self.x+self.width/2,self.y+self.height/2,scale=factor,opacity=opacity,
                anchor=((self.x+self.width/2)/(image.width/draw.S),(self.y+self.height/2)/(image.height/draw.S)))
        else:
            if self.preset=='ghost_echo':
                for offset in (12,6): draw.paste(image,art,(offset*draw.S,0),opacity*.15)
            draw.paste(image,art,amount=opacity)
