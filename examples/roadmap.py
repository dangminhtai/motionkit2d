"""v1 demo: real polygon morph, gravity particles and procedural character."""
from motionkit2d import (Character, Transform, Scene, SceneGraph, Node, Video,
    Emitter, morph_polygon, draw, Rect)

actor=Character(transform=Transform(90,155,.55)).perform(body='walk',arms='wave',face='happy')
emitter=Emitter(position=(225,110),rate=12,lifetime=.8,burst=6,seed=9,shape='heart')

def shape(image,frame):
    points=morph_polygon(((180,50),(230,50),(230,95),(180,95)),
        ((205,25),(250,75),(205,110),(160,75)),frame.progress)
    draw.polygon(draw.draw(image),points,'#7AE3DD')

VIDEO=Video([Scene('Morph and particles',1,SceneGraph([
    Node('actor',actor),Node('shape',shape,bounds=Rect(160,25,90,85)),
    Node('particles',emitter,bounds=Rect(195,45,60,80))]))],
    width=320,height=180,fps=24,background='#23334A')
