"""Responsive safe insets, fit/arrange helpers and bounding-box diagnostics."""
from dataclasses import dataclass
from math import isfinite

from .layout import Rect
from .rig import Transform


@dataclass(frozen=True)
class SafeZone:
    left: float = .06
    top: float = .06
    right: float = .06
    bottom: float = .06

    def rect(self,width,height):
        if not all(isfinite(v) and v>=0 for v in (self.left,self.top,self.right,self.bottom)) or self.left+self.right>=1 or self.top+self.bottom>=1:
            raise ValueError('Invalid fractional safe insets')
        if width<=0 or height<=0: raise ValueError('Positive canvas required')
        return Rect(width*self.left,height*self.top,width*(1-self.left-self.right),height*(1-self.top-self.bottom))


def overlaps(a,b):
    return a.x<b.x+b.width and b.x<a.x+a.width and a.y<b.y+b.height and b.y<a.y+a.height


def fit(bounds,target,*,padding=0):
    if min(bounds.width,bounds.height,target.width-2*padding,target.height-2*padding)<=0 or padding<0:
        raise ValueError('Invalid fit bounds')
    scale=min((target.width-2*padding)/bounds.width,(target.height-2*padding)/bounds.height)
    return Transform(target.x+target.width/2-(bounds.x+bounds.width/2)*scale,
                     target.y+target.height/2-(bounds.y+bounds.height/2)*scale,scale)


def arrange(count,region,*,columns=None,gap=12):
    if type(count) is not int or count<1 or gap<0: raise ValueError('Invalid arrangement')
    columns=columns or count
    if type(columns) is not int or columns<1: raise ValueError('Invalid columns')
    rows=(count+columns-1)//columns
    width=(region.width-(columns-1)*gap)/columns
    height=(region.height-(rows-1)*gap)/rows
    if min(width,height)<=0: raise ValueError('Gap exceeds available region')
    return tuple(Rect(region.x+(i%columns)*(width+gap),region.y+(i//columns)*(height+gap),width,height) for i in range(count))


def composition(name,width,height,*,safe=SafeZone()):
    area=safe.rect(width,height)
    if name=='close_up': return (area,)
    if name in {'two_shot','split'}: return arrange(2,area,gap=width*.04 if name=='two_shot' else 0)
    raise ValueError(f'Unknown composition: {name}')
