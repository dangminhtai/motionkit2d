"""Pick up, hand over and place/release one visible prop per scene."""
from motionkit2d import (Asset, Character, Choreography, Node, Prop, Scene,
                         SceneGraph, Transform, Video, draw)


def make_prop(actor,at,hand='hand_right'):
    asset=Asset('demo.token',(12,12),{'grip':(6,6)},
                lambda image:draw.oval(draw.draw(image),6,6,6,6,'#F9C54C'))
    x,y=actor.anchor(hand,at)
    return Prop(asset,transform=Transform(x-6,y-6))


def pick_scene():
    actor=Character(transform=lambda t:Transform(100+20*min(t,.5),220))
    prop=make_prop(actor,.5)
    movement=Choreography(prop).pick_up(actor,at=.5).release(at=1.5,gravity=(0,160))
    return Scene('pick and release',2,SceneGraph([Node('actor',actor),Node('prop',movement)]))


def handoff_scene():
    first=Character(transform=lambda t:Transform(80+20*min(t,1),220))
    point=first.anchor('hand_right',1)
    other=Character()
    local=other.local_anchor('hand_left',1)
    x,y=point[0]-local[0],point[1]-local[1]
    second=Character(transform=lambda t:Transform(x+15*max(0,t-1),y))
    prop=make_prop(first,0)
    movement=Choreography(prop).pick_up(first,at=0).hand_over(second,hand='hand_left',at=1)
    return Scene('hand over',2,SceneGraph([Node('first',first),Node('second',second),Node('prop',movement)]))


def place_scene():
    actor=Character(transform=lambda t:Transform(120+12*t,220))
    prop=make_prop(actor,0)
    movement=Choreography(prop).pick_up(actor,at=0).place(at=1.5)
    return Scene('place',2,SceneGraph([Node('actor',actor),Node('prop',movement)]))


VIDEO=Video([pick_scene(),handoff_scene(),place_scene()],width=320,height=240,fps=12)
