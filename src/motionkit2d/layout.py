"""Safe canvas layout and glyph-measured Vietnamese text with shrink overflow."""
from dataclasses import dataclass
from unicodedata import normalize
import re

from . import draw


@dataclass(frozen=True)
class Rect:
    x: float
    y: float
    width: float
    height: float

    def __post_init__(self):
        from math import isfinite
        if not all(isfinite(v) for v in (self.x,self.y,self.width,self.height)) or min(self.width,self.height)<0:
            raise ValueError('Rect requires finite coordinates and nonnegative dimensions')

    def anchor(self,u,v):
        return self.x+u*self.width,self.y+v*self.height

    def contains(self,point):
        x,y=point
        return self.x<=x<=self.x+self.width and self.y<=y<=self.y+self.height


class Layout:
    def __init__(self,width,height,*,margin=.06):
        if width<=0 or height<=0 or not 0<=margin<.5:
            raise ValueError('Invalid layout dimensions or margin')
        self.canvas=Rect(0,0,width,height)
        self.safe=Rect(width*margin,height*margin,width*(1-2*margin),height*(1-2*margin))

    def anchor(self,u,v,*,safe=True):
        return (self.safe if safe else self.canvas).anchor(u,v)


@dataclass(frozen=True)
class TextBlock:
    lines: tuple
    size: int
    line_height: float
    width: float
    height: float

    def draw(self,im,x,y,*,color=draw.WHITE,style='sans'):
        # draw.text uses vertical center; reserve full metrics height for each row.
        for i,line in enumerate(self.lines):
            draw.text(im,x,y+(i+.5)*self.line_height,line,self.size,
                      c=color,style=style,align='left')


def text_block(value,width,height,*,size=32,min_size=12,style='sans'):
    """Preserve explicit newlines; break long words; shrink or raise on overflow.

    NFC normalization keeps Vietnamese combining accents with their base glyph.
    Width and line height are measured using the same bundled font as drawing.
    """
    if width<=0 or height<=0 or min_size<1 or size<min_size:
        raise ValueError('Invalid text bounds or font size range')
    value=normalize('NFC',value)
    for current in range(int(size),int(min_size)-1,-1):
        face=draw.font(current,style)
        measure=lambda text:face.getlength(text)/draw.S
        lines=[]
        for paragraph in value.split('\n'):
            line=''
            for word in re.findall(r'\S+',paragraph):
                trial=(line+' '+word).strip()
                if measure(trial)<=width:
                    line=trial
                    continue
                if line:
                    lines.append(line)
                line=''
                for char in word:
                    if line and measure(line+char)>width:
                        lines.append(line)
                        line=''
                    line+=char
            lines.append(line)
        line_height=sum(face.getmetrics())/draw.S*1.12
        actual_width=max((measure(line) for line in lines),default=0)
        actual_height=len(lines)*line_height
        if actual_width<=width and actual_height<=height:
            return TextBlock(tuple(lines),current,line_height,actual_width,actual_height)
    raise ValueError('Text exceeds bounds at minimum font size')
