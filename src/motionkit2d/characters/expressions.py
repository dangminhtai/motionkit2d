"""Facial parameters sampled without render history."""
from dataclasses import dataclass, replace
from math import isfinite

from .. import draw
from ..effects import curve

EXPRESSIONS = {
    'neutral': (0, 0, 0), 'happy': (1, -.2, .15),
    'sad': (-1, .7, 0), 'anxious': (-.5, .9, .3),
    'angry': (-.6, -1, .2), 'surprised': (0, .8, 1),
    'laugh': (1, -.4, .8), 'cry': (-1, .8, .5),
}


@dataclass(frozen=True)
class Face:
    expression: str = 'neutral'
    intensity: float = 1
    gaze: tuple = (0, 0)
    blink: bool = False
    tears: float = 0
    # Continuous smile, brow and mouth-opening controls for transitions.
    controls: tuple | None = None

    def __post_init__(self):
        if self.expression not in EXPRESSIONS:
            raise ValueError(f'Unknown expression: {self.expression}')
        values = (self.intensity, self.tears, *self.gaze)
        if len(self.gaze) != 2 or not all(isfinite(v) for v in values):
            raise ValueError('Face parameters must be finite')
        if not 0 <= self.intensity <= 1 or not 0 <= self.tears <= 1 or any(abs(v)>1 for v in self.gaze):
            raise ValueError('Intensity/tears in [0,1]; gaze in [-1,1]')
        if self.controls is not None and (len(self.controls)!=3 or not all(isfinite(v) for v in self.controls)):
            raise ValueError('Face controls need three finite values')

    def values(self):
        return self.controls if self.controls is not None else tuple(v*self.intensity for v in EXPRESSIONS[self.expression])

    def blend(self, other, amount):
        p=max(0,min(1,amount))
        if p==0: return self
        if p==1: return other
        lerp=lambda a,b:a+(b-a)*p
        return replace(other, controls=tuple(lerp(a,b) for a,b in zip(self.values(),other.values())),
            gaze=tuple(lerp(a,b) for a,b in zip(self.gaze,other.gaze)),
            tears=lerp(self.tears,other.tears), blink=self.blink if p<.5 else other.blink)

    def draw(self, image, transform, center, head=1, view='profile'):
        if view=='back':
            return
        hx,hy=center
        d=draw.draw(image)
        point=lambda x,y:transform.point((hx+x*head,hy+y*head))
        line=lambda pts,c,w=1.4:draw.line(d,[point(x,y) for x,y in pts],c,w*head*transform.scale,True)
        smile,brow,opening=self.values()
        eyes=(-7,8) if view=='front' else (9,)
        for x in eyes:
            if self.blink:
                line([(x-2,1),(x+2,1)],'#273447')
            else:
                ex,ey=x+2*self.gaze[0],1+2*self.gaze[1]
                line([(ex,ey-.8),(ex,ey+.8)],'#273447',2.4)
            line([(x-3,-5-brow*2),(x+3,-5+brow*2)],'#493B39')
            if self.tears:
                line([(x,5),(x,5+16*self.tears)],'#79CFF5',2)
        mx=0 if view=='front' else 10
        if opening>.15:
            # Polygon follows the same transform as the rig, including flip.
            draw.polygon(d,[point(mx-3,9),point(mx+3,9),point(mx+2,10+7*opening),point(mx-2,10+7*opening)],'#773C45')
        else:
            line([(mx-4,10),(mx,10+3*smile),(mx+4,10)],'#9E5D53')


def expression_transition(before='neutral', after='happy', duration=.5, *, start=0, ease='smooth'):
    if not isfinite(duration) or duration<=0 or not isfinite(start):
        raise ValueError('Expression transition requires finite start and positive duration')
    a=Face(before) if isinstance(before,str) else before
    b=Face(after) if isinstance(after,str) else after
    curve(0,ease)
    return lambda t:a.blend(b,curve((t-start)/duration,ease))
