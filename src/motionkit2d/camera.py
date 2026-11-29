"""World-space camera; positive rotation follows the rig's CCW convention."""
from dataclasses import dataclass, replace
from math import isfinite, sin, pi, exp

from .rig import Transform


@dataclass(frozen=True)
class Camera2D:
    x: float = 0
    y: float = 0
    scale: float = 1
    rotation: float = 0

    def __post_init__(self):
        Transform(self.x,self.y,self.scale,self.rotation)

    def transform(self,width,height):
        tr=Transform(scale=self.scale,rotation=-self.rotation)
        dx,dy=tr.vector((-self.x,-self.y))
        return Transform(width/2+dx,height/2+dy,self.scale,-self.rotation)

    def world_to_screen(self,point,width,height):
        return self.transform(width,height).point(point)

    def screen_to_world(self,point,width,height):
        from .scene_graph import inverse_point
        return inverse_point(self.transform(width,height),point)

    def pan(self,dx,dy): return replace(self,x=self.x+dx,y=self.y+dy)
    def zoom(self,factor): return replace(self,scale=self.scale*factor)
    def focus_on(self,point): return replace(self,x=point[0],y=point[1])
    def dolly(self,point,factor): return self.focus_on(point).zoom(factor)
    def follow(self,target,t=0,anchor='head'): return self.focus_on(target.anchor(anchor,t))

    def shake(self,t,*,amplitude=3,frequency=18):
        return self.pan(amplitude*sin(t*frequency*2*pi),amplitude*sin(t*frequency*2*pi*1.37))

    def impulse(self,t,*,start=0,duration=.4,amplitude=8):
        if duration<=0 or not all(isfinite(v) for v in (t,start,duration,amplitude)):
            raise ValueError('Invalid camera impulse')
        elapsed=t-start
        return self if elapsed<0 or elapsed>=duration else self.shake(elapsed,amplitude=amplitude*exp(-6*elapsed/duration))

    def parallax(self,depth):
        if not isfinite(depth) or depth<0: raise ValueError('Depth must be nonnegative')
        return replace(self,x=self.x*depth,y=self.y*depth)

    def frame_subjects(self,bounds,width,height,*,padding=30):
        bounds=tuple(bounds)
        if not bounds or padding<0 or width<=2*padding or height<=2*padding:
            raise ValueError('Invalid framing bounds or padding')
        x0=min(b.x for b in bounds); y0=min(b.y for b in bounds)
        x1=max(b.x+b.width for b in bounds); y1=max(b.y+b.height for b in bounds)
        scale=min((width-2*padding)/max(1,x1-x0),(height-2*padding)/max(1,y1-y0))
        return Camera2D((x0+x1)/2,(y0+y1)/2,scale)
