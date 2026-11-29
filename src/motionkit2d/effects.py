"""Sample motion and composite art at an arbitrary timestamp."""
from bisect import bisect_right
from dataclasses import dataclass
from math import cos, pi, sin, exp, isfinite

from PIL import Image

from .draw import S, box, clamp, draw, mix, paste, rgba


def curve(progress, easing='smooth'):
    """Return eased progress for linear, smooth, in, out, or in_out."""
    p=clamp(progress)
    match easing:
        case 'linear':
            return p
        case 'smooth':
            return p*p*(3-2*p)
        case 'in':
            return p*p
        case 'out':
            return 1-(1-p)**2
        case 'in_out':
            return (1-cos(pi*p))/2
        case 'back':
            return 1+2.70158*(p-1)**3+1.70158*(p-1)**2
        case 'bounce':
            if p<1/2.75: return 7.5625*p*p
            if p<2/2.75: return 7.5625*(p-1.5/2.75)**2+.75
            if p<2.5/2.75: return 7.5625*(p-2.25/2.75)**2+.9375
            return 7.5625*(p-2.625/2.75)**2+.984375
        case 'elastic':
            return p if p in (0,1) else 2**(-10*p)*sin((p*10-.75)*2*pi/3)+1
        case 'spring':
            return p if p in (0,1) else (1-exp(-7*p)*cos(12*p))/(1-exp(-7)*cos(12))
        case _:
            raise ValueError(f'Unknown easing {easing!r}')


def _interpolate(start,end,p):
    if isinstance(start,str) and isinstance(end,str):
        return mix(start,end,clamp(p))
    if isinstance(start,tuple) and isinstance(end,tuple):
        return tuple(_interpolate(a,b,p) for a,b in zip(start,end,strict=True))
    return start+(end-start)*p


def tween(t,start,end,before=0,after=1,*,ease='smooth'):
    """Interpolate numbers, tuples, or RGB color strings over seconds."""
    if end<start:
        raise ValueError('end must be at or after start')
    if t<start:
        return before
    if t>=end:
        return after
    return _interpolate(before,after,curve((t-start)/(end-start),ease))


@dataclass(frozen=True)
class Key:
    time: float
    value: object
    ease: str = 'smooth'


class Track:
    """Keyframes sampled in seconds. An outgoing segment uses its first key's ease."""

    def __init__(self,*keys):
        self.keys=tuple(keys)
        self.times=tuple(key.time for key in self.keys)
        if not keys or any(not isfinite(t) for t in self.times) or any(a>=b for a,b in zip(self.times,self.times[1:])):
            raise ValueError('Track requires one or more keys in strictly increasing order')
        for key in self.keys:
            curve(0,key.ease)

    def __call__(self,t):
        offset=bisect_right(self.times,t)
        if offset==0:
            return self.keys[0].value
        if offset==len(self.keys):
            return self.keys[-1].value
        start,end=self.keys[offset-1:offset+1]
        return tween(t,start.time,end.time,start.value,end.value,ease=start.ease)


def layer(width,height):
    """Make a transparent, 2× supersampled group for vector drawing."""
    return Image.new('RGBA',(round(width*S),round(height*S)))


def sprite(canvas,image,x,y,*,scale=1,rotation=0,opacity=1,anchor=(.5,.5)):
    """Composite a PIL image using design-pixel coordinates and a fractional pivot."""
    if getattr(canvas,'_motionkit_gpu',False):
        return canvas.sprite(image,x,y,scale=scale,rotation=rotation,opacity=opacity,anchor=anchor)
    if scale<=0 or opacity<=0:
        return
    source=image.convert('RGBA') if image.mode!='RGBA' else image
    if scale!=1:
        source=source.resize(tuple(max(1,round(v*scale)) for v in source.size),Image.Resampling.LANCZOS)
    ax,ay=(dimension*fraction for dimension,fraction in zip(source.size,anchor,strict=True))
    if rotation:
        # Rotation preserves the anchor by moving it relative to the rotated center.
        from math import radians
        angle=radians(rotation)
        dx,dy=ax-source.width/2,ay-source.height/2
        source=source.rotate(rotation,expand=True,resample=Image.Resampling.BICUBIC)
        ax=source.width/2+dx*cos(angle)+dy*sin(angle)
        ay=source.height/2-dx*sin(angle)+dy*cos(angle)
    paste(canvas,source,(round(x*S-ax),round(y*S-ay)),opacity)


def ripple(im,x,y,t,*,start=0,duration=1,radii=(12,125),color='#65E595',width=1.5,
           count=3,gap=.14,opacity=.6):
    """Draw concentric rings with staggered starts and a sinusoidal fade."""
    if duration<=0:
        raise ValueError('ripple duration must be positive')
    d=draw(im)
    for index in range(count):
        p=(t-start-index*gap)/duration
        if 0<p<1:
            r=tween(p,0,1,*radii,ease='out')
            d.ellipse(box(x,y,r,r),outline=rgba(color,opacity*sin(pi*p)),
                      width=max(1,round(width*S)))


def wash(im,color,opacity):
    """Blend the entire canvas toward a solid color in place."""
    if getattr(im,'_motionkit_gpu',False):
        return im.wash(color,opacity)
    im.paste(Image.blend(im,Image.new(im.mode,im.size,color),clamp(opacity)))
