"""Procedural action clips. Time is seconds; sampling is deterministic.

Social clips provide gestures; partner placement and object transfer use
scene transforms and Attachment constraints, not an automatic planner.
"""
from dataclasses import dataclass, replace
from math import sin, cos, pi, isfinite

from .expressions import Face

_NAMES = ('stand walk breathe blink idle look_around run turn step_back walk_away '
          'lie_down lean kneel crouch wave point nod shake_head cry laugh tremble sigh '
          'texting scroll phone_call check_phone hug handshake hold_hands push_away '
          'pick_up put_down drink throw').split()


def action_names():
    return tuple(_NAMES)


@dataclass(frozen=True)
class Action:
    name: str
    speed: float = 1
    intensity: float = 1

    def __post_init__(self):
        if self.name not in _NAMES:
            raise ValueError(f'Unknown action: {self.name}')
        if not isfinite(self.speed) or self.speed<=0 or not isfinite(self.intensity) or not 0<=self.intensity<=1:
            raise ValueError('Action needs positive speed and intensity in [0,1]')

    def pose(self,t,appearance):
        from ..rig import Pose, stand, walk, sit, reach
        n=self.name; t=t*self.speed; s=sin(2*pi*t); c=cos(2*pi*t)
        base=stand(appearance)
        if n in {'walk','walk_away','step_back','run'}:
            result=walk(-t if n=='step_back' else t,appearance,stride=34 if n=='run' else 22,period=.45 if n=='run' else .8)
            return base.blend(result,self.intensity)
        j=dict(base.joints)
        if n=='turn':
            j={k:(x*cos(pi*min(1,max(0,t))),y) for k,(x,y) in j.items()}
        if n in {'breathe','idle','sigh','cry','laugh','tremble'}:
            offset=(1.5*s if n not in {'tremble','cry'} else 1.5*sin(35*t))
            for k,(x,y) in j.items():
                if k not in {'feet','foot_left','foot_right'}:
                    j[k]=(x+(offset if n=='tremble' else 0),y+offset)
        if n in {'crouch','kneel'}:
            j=dict(sit(appearance).joints)
            for k in ('hip','head','shoulder_left','shoulder_right','elbow_left','elbow_right','hand_left','hand_right'):
                x,y=j[k]; j[k]=(x,y+30)
            if n=='kneel': j['knee_left']=(-20,-3); j['foot_left']=(-50,0)
        if n=='lie_down':
            j={k:(-y,x-20) for k,(x,y) in j.items()}
        if n=='lean':
            j={k:(x-y*.18,y) for k,(x,y) in j.items()}
        if n in {'nod','shake_head'}:
            x,y=j['head']; j['head']=(x+(4*s if n=='shake_head' else 0),y+(3*s if n=='nod' else 0))
        targets={
            'wave':(46+8*s,-199), 'point':(89,-168),
            'texting':(20,-142), 'scroll':(20+3*s,-142),
            'check_phone':(25,-144), 'phone_call':(23,-191),
            'hug':(47,-151), 'handshake':(60,-125),
            'hold_hands':(55,-110), 'push_away':(80,-160),
            'pick_up':(30,-105+25*c), 'put_down':(30,-105-25*c),
            'drink':(18,-185), 'throw':(35+35*s,-175-15*c),
        }
        if n in targets:
            # Targets are relative to the actual shoulder, so torso proportions work.
            tx,ty=targets[n]; shoulder=j['shoulder_right']
            target=(shoulder[0]+tx-17,shoulder[1]+ty+168)
            dx,dy=target[0]-shoulder[0],target[1]-shoulder[1]
            distance=(dx*dx+dy*dy)**.5
            if distance>77:
                target=(shoulder[0]+dx*77/distance,shoulder[1]+dy*77/distance)
            j=dict(reach(Pose(j),target).joints)
            if n in {'texting','hug'}:
                right=j['hand_right']; left=j['shoulder_left']
                target=(right[0]-12,right[1]+3)
                dx,dy=target[0]-left[0],target[1]-left[1]; distance=(dx*dx+dy*dy)**.5
                if distance>77: target=(left[0]+dx*77/distance,left[1]+dy*77/distance)
                j=dict(reach(Pose(j),target,side='left',bend=-1).joints)
        return base.blend(Pose(j),self.intensity)

    def face(self,t,base):
        if self.name=='blink': return replace(base,blink=(t*self.speed)%3<.12)
        if self.name=='look_around': return replace(base,gaze=(sin(t*self.speed*2),0))
        if self.name=='cry': return Face('cry',self.intensity,tears=self.intensity)
        if self.name=='laugh': return Face('laugh',self.intensity)
        return base


class Performance:
    """Override selected arm/head joints while retaining the base body's gait."""
    def __init__(self, appearance, *, body=None, arms=None, head=None, face=None, gaze=None):
        self.appearance=appearance
        self.channels={name:Action(value) if isinstance(value,str) else value
                       for name,value in dict(body=body,arms=arms,head=head).items()}
        if any(value is not None and not isinstance(value,Action) for value in self.channels.values()):
            raise TypeError('Performance channels require Action or action name')
        self.expression=Face(face) if isinstance(face,str) else face or Face()
        self.gaze=gaze

    def pose(self,t):
        from ..rig import Pose, stand
        body=self.channels['body']
        j=dict((body.pose(t,self.appearance) if body else stand(self.appearance)).joints)
        for channel,keys in (('arms',('elbow_left','elbow_right','hand_left','hand_right')),('head',('head',))):
            clip=self.channels[channel]
            if clip:
                overlay=clip.pose(t,self.appearance).joints
                # Align arm overrides to the body's moving shoulders.
                for key in keys:
                    side=key.rsplit('_',1)[-1]
                    anchor='shoulder_'+side if channel=='arms' else 'hip'
                    delta=tuple(a-b for a,b in zip(j[anchor],overlay[anchor]))
                    j[key]=tuple(v+d for v,d in zip(overlay[key],delta))
        return Pose(j)

    def face(self,t):
        result=self.expression(t) if callable(self.expression) else self.expression
        for clip in self.channels.values():
            if clip: result=clip.face(t,result)
        if self.gaze is not None: result=replace(result,gaze=self.gaze(t) if callable(self.gaze) else self.gaze)
        return result
