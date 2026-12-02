"""Camera, prop hand contact and reviewed word timing in one previewable VIDEO."""
from motionkit2d import (AnimatedText, Asset, Camera2D, Character, Choreography,
                         Node, Prop, Scene, SceneGraph, Transform, Video,
                         WordTiming, Rect, draw)


actor=Character(transform=lambda t:Transform(100+24*t,220))
asset=Asset('demo.token',(12,12),{'grip':(6,6)},
            lambda image:draw.oval(draw.draw(image),6,6,6,6,'#F9C54C'))
x,y=actor.anchor('hand_right',0)
prop=Prop(asset,transform=Transform(x-6,y-6))
action=Choreography(prop).pick_up(actor,at=0).release(at=1.2,gravity=(0,130))
caption=AnimatedText('Xin chào',preset='karaoke',enter=0,hold=1.6,exit=.2,
                     start=.1,x=20,y=18,width=200,height=48,size=20,
                     word_timings=(WordTiming('Xin',.1,.5),
                                   WordTiming('chào',.6,1.0)))
graph=SceneGraph([Node('actor',actor),Node('prop',action),
                  Node('decoration',opacity=.5),
                  Node('sprite',Prop(asset,transform=Transform(270,140,1.5,20,True)),
                       parent='decoration',clip=Rect(266,136,16,14)),
                  Node('caption',caption,screen_space=True,bounds=caption.bounds)],
                 camera=lambda t:Camera2D(145+12*t,120))
VIDEO=Video([Scene('integrated',2,graph)],width=320,height=240,fps=12)
