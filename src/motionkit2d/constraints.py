"""Stateless spatial constraints and deterministic grid navigation."""
from dataclasses import replace
from heapq import heappop, heappush
from math import hypot, isfinite, ceil

from .layout import Rect
from .rig import Transform
from .composition import overlaps


def align(bounds,target,*,anchor=(.5,.5),target_anchor=(.5,.5),offset=(0,0)):
    a=bounds.anchor(*anchor); b=target.anchor(*target_anchor)
    return Transform(b[0]-a[0]+offset[0],b[1]-a[1]+offset[1])


def contain(bounds,region):
    if bounds.width>region.width or bounds.height>region.height:
        raise ValueError('Object cannot fit region')
    x=min(max(bounds.x,region.x),region.x+region.width-bounds.width)
    y=min(max(bounds.y,region.y),region.y+region.height-bounds.height)
    return Transform(x-bounds.x,y-bounds.y)


def collisions(graph,t):
    ids=list(graph.nodes); result=[]
    for i,a in enumerate(ids):
        ba=graph.world_bounds(a,t)
        for b in ids[i+1:]:
            bb=graph.world_bounds(b,t)
            if ba and bb and overlaps(ba,bb): result.append((a,b))
    return result


class MotionPath:
    """Constant-speed polyline. Clamp at endpoints; no history dependency."""
    def __init__(self,points,*,speed=100,start=0):
        self.points=tuple(tuple(p) for p in points)
        if not self.points or not all(len(p)==2 and all(isfinite(v) for v in p) for p in self.points):
            raise ValueError('Finite 2D path required')
        if not isfinite(speed) or speed<=0 or not isfinite(start): raise ValueError('Invalid path timing')
        self.speed,self.start=speed,start
        self.lengths=tuple(hypot(b[0]-a[0],b[1]-a[1]) for a,b in zip(self.points,self.points[1:]))
        self.duration=sum(self.lengths)/speed

    def __call__(self,t):
        if not isfinite(t): raise ValueError('Finite path time required')
        distance=max(0,(t-self.start)*self.speed)
        for a,b,length in zip(self.points,self.points[1:],self.lengths):
            if distance<length:
                p=distance/length
                return tuple(x+(y-x)*p for x,y in zip(a,b))
            distance-=length
        return self.points[-1]


def find_path(start,end,region,obstacles=(),*,cell=10,clearance=0):
    """Four-neighbor A*. Obstacles include clearance; endpoints must lie on grid.

    Grid anchored at region origin; returned segments are axis aligned, preventing
    diagonal corner cutting. Bounds of obstacles are treated as closed.
    """
    if not isfinite(cell) or cell<=0 or clearance<0: raise ValueError('Invalid navigation parameters')
    def index(p):
        q=tuple(round((v-o)/cell) for v,o in zip(p,(region.x,region.y)))
        if hypot(*(a-b for a,b in zip(point(q),p)))>1e-7: raise ValueError('Endpoints must be grid aligned')
        return q
    def point(q): return region.x+q[0]*cell,region.y+q[1]*cell
    expanded=[Rect(b.x-clearance,b.y-clearance,b.width+2*clearance,b.height+2*clearance) for b in obstacles]
    def valid(q):
        p=point(q)
        return region.contains(p) and not any(b.contains(p) for b in expanded)
    a,b=index(start),index(end)
    if not valid(a) or not valid(b): raise ValueError('Endpoint outside walkable space')
    queue=[(0,a)]; costs={a:0}; parents={}
    while queue:
        _,q=heappop(queue)
        if q==b:
            path=[q]
            while q!=a: q=parents[q]; path.append(q)
            return tuple(point(v) for v in reversed(path))
        for n in ((q[0]+1,q[1]),(q[0]-1,q[1]),(q[0],q[1]+1),(q[0],q[1]-1)):
            if not valid(n): continue
            # Check the whole segment, including obstacles thinner than a cell.
            p0,p1=point(q),point(n)
            segment=Rect(min(p0[0],p1[0])-1e-9,min(p0[1],p1[1])-1e-9,abs(p1[0]-p0[0])+2e-9,abs(p1[1]-p0[1])+2e-9)
            if any(overlaps(segment,o) for o in expanded): continue
            cost=costs[q]+1
            if cost<costs.get(n,float('inf')):
                costs[n]=cost; parents[n]=q
                heappush(queue,(cost+abs(n[0]-b[0])+abs(n[1]-b[1]),n))
    raise ValueError('No walkable path')
