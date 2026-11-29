"""Python equivalent: walking, holding a phone, expression and moving camera."""
from motionkit2d import (Appearance, CharacterBuilder, Face, Transform, Prop, Attachment,
    SceneGraph, Node, Camera2D, Bedroom, AnimatedText, Video, Scene, catalog, expression_transition)

actor=CharacterBuilder(hairstyle='ponytail',outfit='jacket',accessories=('watch',),view='front').build(
    transform=lambda t:Transform(210+25*t,300,.85))
actor.perform(body='walk',arms='texting',head='nod',
    face=expression_transition(Face('anxious'),Face('happy'),1,start=1))
phone=Attachment(Prop(catalog.get('electronics.phone'),transform=Transform(scale=.17)),
    'grip',actor,'hand_right')
room=Bedroom(width=640,height=360,time_of_day='night',theme='neon')
graph=SceneGraph([*room.nodes(),Node('actor',actor,z_index=20),Node('phone',phone,z_index=21),
    Node('title',AnimatedText('Một khoảnh khắc',x=35,y=22,width=570,height=60,
        preset='word',enter=.6,hold=2.1,exit=.3,size=28),screen_space=True)],
    camera=lambda t:Camera2D(320+t*6,180,1+t*.02))
VIDEO=Video([Scene('Diễn xuất và attachment',3,graph)],width=640,height=360,fps=24)
