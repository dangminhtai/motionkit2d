"""Deterministic particles, polygon interpolation and small 2D dynamics."""
from dataclasses import dataclass
from math import exp, cos, sin, sqrt, isfinite, floor
import random

from . import draw


def morph_polygon(before,after,progress):
    a,b=tuple(before),tuple(after)
    if len(a)!=len(b) or len(a)<3: raise ValueError('Matching polygon vertices required')
    if any(len(p)!=2 or not all(isfinite(v) for v in p) for p in (*a,*b)) or not isfinite(progress):
        raise ValueError('Finite polygon coordinates required')
    p=max(0,min(1,progress))
    return tuple(tuple(x+(y-x)*p for x,y in zip(v,w)) for v,w in zip(a,b))


@dataclass(frozen=True)
class Ballistic:
    position: tuple = (0,0)
    velocity: tuple = (0,0)
    gravity: tuple = (0,980)

    def __post_init__(self):
        if any(len(p)!=2 or not all(isfinite(v) for v in p) for p in (self.position,self.velocity,self.gravity)):
            raise ValueError('Finite 2D vectors required')

    def __call__(self,t):
        if not isfinite(t) or t<0: raise ValueError('Time must be finite and nonnegative')
        return tuple(p+v*t+.5*g*t*t for p,v,g in zip(self.position,self.velocity,self.gravity))

    def bounce(self,t,*,floor_y,restitution=.6,radius=0,step=1/240):
        """Fixed-step replay with ground contact. Never advances mutable state."""
        if not all(isfinite(v) for v in (t,restitution,radius,step,floor_y)) or t<0 or not 0<=restitution<=1 or radius<0 or step<=0:
            raise ValueError('Invalid collision parameters')
        x,y=self.position; vx,vy=self.velocity
        for i in range(int(t/step)+1):
            dt=min(step,max(0,t-i*step))
            x+=vx*dt+.5*self.gravity[0]*dt*dt
            y+=vy*dt+.5*self.gravity[1]*dt*dt
            vx+=self.gravity[0]*dt; vy+=self.gravity[1]*dt
            if y>floor_y-radius:
                y=floor_y-radius
                if vy>0: vy=-vy*restitution
        return x,y


def spring(t,*,initial=0,target=1,velocity=0,frequency=3,damping=.5):
    """Analytical underdamped/critical/overdamped spring with initial velocity."""
    if not all(isfinite(v) for v in (t,initial,target,velocity,frequency,damping)) or t<0 or frequency<=0 or damping<0:
        raise ValueError('Invalid spring parameters')
    w=frequency*6.283185307179586; x=initial-target
    if damping<1:
        wd=w*sqrt(1-damping*damping)
        return target+exp(-damping*w*t)*(x*cos(wd*t)+(velocity+damping*w*x)/wd*sin(wd*t))
    if damping==1: return target+exp(-w*t)*(x+(velocity+w*x)*t)
    r1=-w*(damping-sqrt(damping*damping-1)); r2=-w*(damping+sqrt(damping*damping-1))
    a=(velocity-r2*x)/(r1-r2)
    return target+a*exp(r1*t)+(x-a)*exp(r2*t)


@dataclass(frozen=True)
class Emitter:
    position: object = (0,0)
    rate: float = 10
    lifetime: float = 1
    velocity: tuple = (0,-40)
    spread: float = 30
    gravity: tuple = (0,20)
    radius: float = 3
    color: str = '#F294AF'
    seed: int = 0
    start: float = 0
    stop: float | None = None
    burst: int = 0
    shape: str = 'disc'

    def __post_init__(self):
        if not all(isfinite(v) for v in (self.rate,self.lifetime,self.spread,self.radius,self.start)) or self.rate<=0 or self.lifetime<=0 or self.spread<0 or self.radius<=0:
            raise ValueError('Invalid emitter parameters')
        if self.stop is not None and (not isfinite(self.stop) or self.stop<self.start): raise ValueError('Invalid emitter stop')
        if type(self.burst) is not int or self.burst<0 or self.shape not in {'disc','heart'}: raise ValueError('Invalid burst or shape')
        Ballistic((0,0),self.velocity,self.gravity)

    def particles(self,t):
        if not isfinite(t): raise ValueError('Finite time required')
        end=min(t,self.stop) if self.stop is not None else t
        last=floor((end-self.start)*self.rate)
        first=max(0,floor((t-self.start-self.lifetime)*self.rate))
        births=[(i,self.start+i/self.rate) for i in range(first,last+1)]
        births.extend((-i-1,self.start) for i in range(self.burst))
        result=[]
        for id,born in births:
            age=t-born
            if not 0<=age<self.lifetime: continue
            rng=random.Random(f'{self.seed}:{id}')
            origin=self.position(born) if callable(self.position) else self.position
            velocity=tuple(v+rng.uniform(-self.spread,self.spread) for v in self.velocity)
            result.append((Ballistic(origin,velocity,self.gravity)(age),1-age/self.lifetime))
        return tuple(result)

    def draw(self,image,t):
        d=draw.draw(image)
        for (x,y),opacity in self.particles(t):
            if self.shape=='heart':
                points=[(x+self.radius*16*sin(i/20*6.283)**3/17,
                         y-self.radius*(13*cos(i/20*6.283)-5*cos(2*i/20*6.283)-2*cos(3*i/20*6.283)-cos(4*i/20*6.283))/17) for i in range(20)]
                draw.polygon(d,points,draw.rgba(self.color,opacity))
            else: draw.oval(d,x,y,self.radius,self.radius,draw.rgba(self.color,opacity))
