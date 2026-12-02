"""Small procedural rig, shared transforms and stateless anchor constraints."""
from dataclasses import dataclass, field
from math import cos, sin, radians, hypot, sqrt, pi, isfinite

from . import draw
from .effects import curve, sprite, layer


@dataclass(frozen=True)
class Transform:
    x: float = 0
    y: float = 0
    scale: float = 1
    rotation: float = 0  # degrees counterclockwise, matching effects.sprite
    flip: bool = False

    def __post_init__(self):
        if not all(isfinite(v) for v in (self.x, self.y, self.scale, self.rotation)) or self.scale <= 0:
            raise ValueError('Transform needs finite values and positive scale')

    def vector(self, point):
        x,y=point
        x*=self.scale*(-1 if self.flip else 1)
        y*=self.scale
        a=radians(self.rotation)
        return cos(a)*x+sin(a)*y, -sin(a)*x+cos(a)*y

    def point(self, point):
        x,y=self.vector(point)
        return self.x+x,self.y+y


def sample(value,t):
    return value(t) if callable(value) else value


@dataclass(frozen=True)
class Appearance:
    skin: str = '#F0BC96'
    shirt: str = '#668BB8'
    trousers: str = '#24364E'
    hair: str = '#282A35'
    hairstyle: str = 'short'
    torso: float = 1
    legs: float = 1
    head: float = 1
    outfit: str = 'shirt'
    accessories: tuple = ()
    head_shape: str = 'round'
    build: float = 1
    view: str = 'profile'
    hands: str = 'open'

    def __post_init__(self):
        if self.hairstyle not in {'short','long','none','curly','bangs','bun','ponytail'}:
            raise ValueError('Unknown hairstyle')
        if self.outfit not in {'shirt','jacket','hoodie','dress'} or self.head_shape not in {'round','oval','square'}:
            raise ValueError('Unknown outfit or head shape')
        if self.view not in {'front','profile','back'} or self.hands not in {'open','fist','point','hold'}:
            raise ValueError('Unknown view or hand pose')
        if set(self.accessories)-{'glasses','headphones','hat','watch'}:
            raise ValueError('Unknown accessory')
        if any(not isfinite(v) or v<=0 for v in (self.torso,self.legs,self.head,self.build)):
            raise ValueError('Body proportions must be finite and positive')


@dataclass(frozen=True)
class Pose:
    joints: dict = field(default_factory=dict)

    def blend(self, other, amount):
        p=max(0,min(1,amount))
        if self.joints.keys()!=other.joints.keys():
            raise ValueError('Poses must have matching joints')
        return Pose({k:tuple(a+(b-a)*p for a,b in zip(v,other.joints[k]))
                     for k,v in self.joints.items()})


def stand(appearance=None):
    a=appearance or Appearance()
    hip=-96*a.legs
    shoulder=hip-72*a.torso
    return Pose(dict(feet=(0,0),hip=(0,hip),head=(0,shoulder-32*a.head),
        shoulder_left=(-17,shoulder),shoulder_right=(17,shoulder),
        elbow_left=(-23,shoulder+34),elbow_right=(25,shoulder+34),
        hand_left=(-22,shoulder+67),hand_right=(27,shoulder+67),
        knee_left=(-12,hip/2),knee_right=(12,hip/2),
        foot_left=(-13,0),foot_right=(15,0)))


def walk(t, appearance=None, *, stride=22, period=.8):
    if period<=0:
        raise ValueError('Walk period must be positive')
    j=dict(stand(appearance).joints)
    phase=2*pi*t/period
    for side,sign in [('left',-1),('right',1)]:
        phase_side=phase+(pi if sign<0 else 0)
        x=sign*10+stride*sin(phase_side)
        lift=-max(0,cos(phase_side))*12
        j['foot_'+side]=(x,lift)
        j['knee_'+side]=(x*.45,j['hip'][1]/2+lift*.5)
        shoulder=j['shoulder_'+side]
        j['hand_'+side]=(shoulder[0]-stride*.6*sin(phase_side),shoulder[1]+65)
        j['elbow_'+side]=((shoulder[0]+j['hand_'+side][0])/2,shoulder[1]+32)
    return Pose(j)


def reach(pose, point, *, side='right', bend=1):
    """Two-link arm IK. Reject unreachable targets rather than stretch limbs."""
    j=dict(pose.joints)
    shoulder=j['shoulder_'+side]
    dx,dy=point[0]-shoulder[0],point[1]-shoulder[1]
    distance=hypot(dx,dy)
    length=39
    if distance>2*length+1e-8:
        raise ValueError('Reach target exceeds arm length')
    height=sqrt(max(0,length*length-distance*distance/4))
    nx,ny=(-dy/distance,dx/distance) if distance else (1,0)
    j['elbow_'+side]=((shoulder[0]+point[0])/2+nx*height*bend,
                          (shoulder[1]+point[1])/2+ny*height*bend)
    j['hand_'+side]=tuple(point)
    return Pose(j)


def sit(appearance=None):
    """Feet origin remains on floor; hip lowers 18 design pixels."""
    j=dict(stand(appearance).joints)
    for key in j:
        if key not in {'feet','foot_left','foot_right','knee_left','knee_right'}:
            j[key]=(j[key][0],j[key][1]+18)
    j.update(knee_left=(36,-47),knee_right=(46,-43),
             foot_left=(38,0),foot_right=(48,0))
    return Pose(j)


def pose_transition(t, start, end, before, after, *, ease='smooth'):
    if end<start:
        raise ValueError('Pose transition end precedes start')
    p=1 if t>=end else 0 if t<=start else curve((t-start)/(end-start),ease)
    return before.blend(after,p)


class Character:
    def __init__(self, appearance=None, *, pose=None, transform=Transform(), face=None):
        from .characters.expressions import Face
        self.appearance=appearance or Appearance()
        self.pose=pose if pose is not None else stand(self.appearance)
        self.transform=transform
        self.face=face or Face()
        self.view=self.appearance.view

    def perform(self, **channels):
        from .characters.actions import Performance
        performance=Performance(self.appearance,**channels)
        self.pose=performance.pose
        self.face=performance.face
        body=performance.channels['body']
        if body and body.name=='turn': self.view=lambda t:'front' if t*body.speed<.3 else 'profile' if t*body.speed<.7 else 'back'
        elif body and body.name=='walk_away': self.view='back'
        return self

    def move_to(self, point):
        from dataclasses import replace
        old=self.transform
        self.transform=lambda t:replace(sample(old,t),x=sample(point,t)[0],y=sample(point,t)[1])
        return self

    def sit_on(self, prop, *, t=0):
        from dataclasses import replace
        self.pose=sit(self.appearance)
        tr=self.world_transform(t)
        seat=prop.anchor('seat',t)
        dx,dy=tr.vector(self.local_anchor('hip',t))
        self.transform=replace(tr,x=seat[0]-dx,y=seat[1]-dy)
        return self

    def world_transform(self,t):
        return sample(self.transform,t)

    def local_anchor(self,name,t):
        return sample(self.pose,t).joints[name]

    def anchor(self,name,t):
        return self.world_transform(t).point(self.local_anchor(name,t))

    def bounds(self,t):
        from .layout import Rect
        j=sample(self.pose,t).joints
        points=list(j.values()); hx,hy=j['head']; a=self.appearance
        points.extend([(hx-40*a.head,hy-35*a.head),(hx+40*a.head,hy+40*a.head),
            (j['hip'][0]-19*a.build,j['hip'][1]+(34 if a.outfit=='dress' else 5)),
            (j['hip'][0]+19*a.build,j['hip'][1]+(34 if a.outfit=='dress' else 5))])
        xs,ys=zip(*points)
        return Rect(min(xs)-8,min(ys)-8,max(xs)-min(xs)+16,max(ys)-min(ys)+16)

    def draw(self,im,t,*,transform=None):
        tr=transform or self.world_transform(t)
        j=sample(self.pose,t).joints
        a=self.appearance
        d=draw.draw(im)
        def limb(names,color,width):
            draw.line(d,[tr.point(j[n]) for n in names],color,width*tr.scale,True)
        def disc(point,radius,color):
            draw.polygon(d,[tr.point((point[0]+radius*cos(i*pi/16),
                                     point[1]+radius*sin(i*pi/16))) for i in range(32)],color)
        limb(['shoulder_left','elbow_left','hand_left'],a.skin,10)
        for side in ['left','right']:
            limb(['hip','knee_'+side,'foot_'+side],a.trousers,13)
            foot=j['foot_'+side]
            draw.line(d,[tr.point((foot[0]-5,foot[1])),tr.point((foot[0]+10,foot[1]))],
                      '#1C2837',9*tr.scale,True)
        hip=j['hip']; sl=j['shoulder_left']; sr=j['shoulder_right']
        width=19*a.build
        hem=hip[1]+(34 if a.outfit=='dress' else 5)
        draw.polygon(d,[tr.point(p) for p in [sl,sr,(hip[0]+width,hem),
                                            (hip[0]-width,hem)]],a.shirt)
        if a.outfit=='jacket':
            draw.line(d,[tr.point(((sl[0]+sr[0])/2,sl[1])),tr.point((hip[0],hem))],'#E3DFD0',3*tr.scale)
        if a.outfit=='hoodie':
            draw.line(d,[tr.point((sl[0]+8,sl[1]+2)),tr.point((sr[0]-8,sr[1]+2))],'#D5D9E2',8*tr.scale,True)
        hx,hy=j['head']
        if a.head_shape=='square':
            draw.polygon(d,[tr.point((hx+x*a.head,hy+y*a.head)) for x,y in [(-18,-18),(18,-18),(18,18),(-18,18)]],a.skin)
        elif a.head_shape=='oval':
            draw.polygon(d,[tr.point((hx+17*a.head*cos(i*pi/16),hy+24*a.head*sin(i*pi/16))) for i in range(32)],a.skin)
        else: disc(j['head'],20*a.head,a.skin)
        if a.hairstyle!='none':
            draw.polygon(d,[tr.point((hx+x*a.head,hy+y*a.head)) for x,y in
                [(-20,2),(-21,-10),(-10,-22),(10,-22),(22,-10),(19,-2),(5,-10),(-10,-6)]],a.hair)
            if a.hairstyle=='long':
                draw.line(d,[tr.point((hx-17,hy-2)),tr.point((hx-23,hy+31))],a.hair,12*tr.scale,True)
            if a.hairstyle=='curly':
                for x,y in [(-18,-12),(-9,-21),(3,-23),(15,-17)]: disc((hx+x*a.head,hy+y*a.head),8*a.head,a.hair)
            if a.hairstyle=='bun': disc((hx-19*a.head,hy-20*a.head),10*a.head,a.hair)
            if a.hairstyle=='ponytail':
                draw.line(d,[tr.point((hx-18*a.head,hy-12*a.head)),tr.point((hx-32*a.head,hy+24*a.head))],a.hair,12*tr.scale*a.head,True)
            if a.hairstyle=='bangs':
                draw.polygon(d,[tr.point((hx+x*a.head,hy+y*a.head)) for x,y in [(-18,-9),(20,-12),(12,4),(0,-3),(-10,5)]],a.hair)
        sample(self.face,t).draw(im,tr,j['head'],a.head,sample(self.view,t))
        if 'glasses' in a.accessories:
            draw.line(d,[tr.point((hx-12,hy+2)),tr.point((hx+17,hy+2))],'#303D58',2*tr.scale)
        if 'headphones' in a.accessories:
            draw.line(d,[tr.point((hx-20,hy+4)),tr.point((hx-20,hy-18)),tr.point((hx+20,hy-18)),tr.point((hx+20,hy+4))],'#A9B4D7',5*tr.scale)
        if 'hat' in a.accessories:
            draw.line(d,[tr.point((hx-24,hy-15)),tr.point((hx+27,hy-15))],'#526D8F',8*tr.scale)
        limb(['shoulder_right','elbow_right','hand_right'],a.skin,10)
        for side in ('left','right'):
            hand=j['hand_'+side]
            disc(hand,6 if a.hands=='fist' else 5.5,a.skin)
            if a.hands in {'open','point'}:
                draw.line(d,[tr.point(hand),tr.point((hand[0]+9,hand[1]-3))],a.skin,3*tr.scale,True)
        if 'watch' in a.accessories:
            disc(j['hand_left'],6,'#E6C375')


class Prop:
    """Asset-local pixels start at top left; transform maps that origin to scene."""
    def __init__(self, asset, *, transform=Transform(), **parameters):
        self.asset=asset
        self.transform=transform
        self.parameters={**asset.defaults,**parameters}
        unknown=self.parameters.keys()-asset.defaults.keys()
        if unknown:
            raise ValueError(f'Unknown asset parameters: {sorted(unknown)}')

    def world_transform(self,t):
        return sample(self.transform,t)

    def local_anchor(self,name,t):
        return self.asset.anchors[name]

    def bounds(self,t):
        from .layout import Rect
        return Rect(0,0,*self.asset.size)

    def anchor(self,name,t):
        return self.world_transform(t).point(self.local_anchor(name,t))

    def draw(self,im,t,*,transform=None):
        from PIL import ImageOps
        tr=transform or self.world_transform(t)
        art=layer(*self.asset.size)
        self.asset.paint(art,**self.parameters)
        if tr.flip:
            art=ImageOps.mirror(art)
        sprite(im,art,tr.x,tr.y,scale=tr.scale,rotation=tr.rotation,
               anchor=(1 if tr.flip else 0,0))


class Attachment:
    """Anchor constraint during [start, release); freeze at exact release time.

    Child transform scale/rotation/flip are relative to target while held.
    Before start the child keeps its independent transform. No render history.
    """
    def __init__(self, child, child_anchor, target, target_anchor, *, start=0, release=None,
                 preserve_world=False):
        if not isfinite(start) or (release is not None and (not isfinite(release) or release<start)):
            raise ValueError('Invalid attachment interval')
        self.child,self.child_anchor,self.target,self.target_anchor=child,child_anchor,target,target_anchor
        self.start,self.release=start,release
        self._relative=None
        if preserve_world:
            parent=target.world_transform(start)
            world=child.world_transform(start)
            self._relative=Transform(scale=world.scale/parent.scale,
                rotation=(world.rotation-parent.rotation)*(-1 if parent.flip else 1),
                flip=parent.flip!=world.flip)

    def world_transform(self,t):
        if t<self.start:
            return self.child.world_transform(t)
        at=min(t,self.release) if self.release is not None else t
        parent=self.target.world_transform(at)
        relative=self._relative if self._relative is not None else self.child.world_transform(at)
        tr=Transform(scale=parent.scale*relative.scale,
                     rotation=parent.rotation+(-relative.rotation if parent.flip else relative.rotation),
                     flip=parent.flip!=relative.flip)
        x,y=self.target.anchor(self.target_anchor,at)
        dx,dy=tr.vector(self.child.local_anchor(self.child_anchor,at))
        return Transform(x-dx,y-dy,tr.scale,tr.rotation,tr.flip)

    def local_anchor(self,name,t):
        return self.child.local_anchor(name,t)

    def bounds(self,t):
        return self.child.bounds(t)

    def anchor(self,name,t):
        return self.world_transform(t).point(self.local_anchor(name,t))

    def draw(self,im,t,*,transform=None):
        self.child.draw(im,t,transform=transform or self.world_transform(t))
