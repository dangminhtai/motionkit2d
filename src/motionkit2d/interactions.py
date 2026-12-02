"""Deterministic prop ownership and release choreography."""
from dataclasses import dataclass
from math import hypot, isfinite

from .dynamics import Ballistic
from .rig import Attachment, Transform


@dataclass(frozen=True)
class _Hold:
    start: float
    attachment: Attachment


@dataclass(frozen=True)
class _HeldReference:
    prop: object
    transform: Transform

    def world_transform(self,t): return self.transform
    def local_anchor(self,name,t): return self.prop.local_anchor(name,t)


class Choreography:
    """One drawable prop with explicit pick-up, hand-off and ballistic release."""
    def __init__(self,prop,*,anchor='grip',tolerance=1):
        if not isfinite(tolerance) or tolerance<0: raise ValueError('Invalid contact tolerance')
        self.prop,self.anchor_name,self.tolerance=prop,anchor,tolerance
        self._holds=[]
        self._release=None

    def approach(self,actor,path):
        actor.move_to(path)
        return self

    def pick_up(self,actor,*,hand='hand_right',at):
        if self._holds or self._release or not isfinite(at) or at<0:
            raise ValueError('Pick-up must be the first nonnegative event')
        if hypot(*(a-b for a,b in zip(self.prop.anchor(self.anchor_name,at),actor.anchor(hand,at))))>self.tolerance:
            raise ValueError('Prop and hand are not in contact at pick-up')
        before=self.prop.world_transform(at)
        candidate=Attachment(_HeldReference(self.prop,before),self.anchor_name,actor,hand,
                             start=at,preserve_world=True)
        after=candidate.world_transform(at)
        if (hypot(before.x-after.x,before.y-after.y)>self.tolerance
            or abs(before.scale-after.scale)>1e-6
            or abs(before.rotation-after.rotation)>1e-6 or before.flip!=after.flip):
            raise ValueError('Pick-up would change the prop transform')
        self._holds.append(_Hold(at,candidate))
        return self

    def hand_over(self,actor,*,hand='hand_right',at):
        if not self._holds or self._release or not isfinite(at) or at<=self._holds[-1].start:
            raise ValueError('Hand-off requires a later held interval')
        before=self.world_transform(at)
        candidate=Attachment(_HeldReference(self.prop,before),self.anchor_name,actor,hand,
                             start=at,preserve_world=True)
        after=candidate.world_transform(at)
        distance=hypot(before.x-after.x,before.y-after.y)
        if (distance>self.tolerance or abs(before.scale-after.scale)>1e-6
            or abs(before.rotation-after.rotation)>1e-6 or before.flip!=after.flip):
            raise ValueError('Recipient cannot take prop continuously at hand-off')
        self._holds.append(_Hold(at,candidate))
        return self

    def release(self,*,at,gravity=(0,980),velocity=None):
        if not self._holds or self._release or not isfinite(at) or at<=self._holds[-1].start:
            raise ValueError('Release requires a later held interval')
        tr=self.world_transform(at)
        previous=self.world_transform(max(self._holds[-1].start,at-1/240))
        dt=at-max(self._holds[-1].start,at-1/240)
        velocity=velocity if velocity is not None else ((tr.x-previous.x)/dt,(tr.y-previous.y)/dt)
        self._release=(at,tr,Ballistic((tr.x,tr.y),velocity,gravity))
        return self

    def place(self,*,at):
        return self.release(at=at,gravity=(0,0),velocity=(0,0))

    def world_transform(self,t):
        if self._release is not None and t>=self._release[0]:
            at,tr,flight=self._release
            x,y=flight(t-at)
            return Transform(x,y,tr.scale,tr.rotation,tr.flip)
        for hold in reversed(self._holds):
            if t>=hold.start: return hold.attachment.world_transform(t)
        return self.prop.world_transform(t)

    def local_anchor(self,name,t): return self.prop.local_anchor(name,t)
    def anchor(self,name,t): return self.world_transform(t).point(self.local_anchor(name,t))
    def bounds(self,t): return self.prop.bounds(t)
    def draw(self,image,t,*,transform=None):
        self.prop.draw(image,t,transform=transform or self.world_transform(t))
