"""Reusable painters that can be combined with user-authored scenes."""
from .draw import GOLD, WHITE, lamp, say, stage
from .effects import tween


def stage_painter(*,theme='green',floor=None,seed=541,dust=60,focus=(.5,.5)):
    """Return a background painter. A None floor leaves the stage seamless."""
    def paint(image,frame):
        stage(image,frame.t,theme=theme,floor=floor,seed=seed,dust=dust,focus=focus)
    return paint


def spotlight_painter(*,x=None,y=64,floor=None,spread=1,pole=180,fade=.55):
    """Return a stage painter with a lamp that lights up on cue."""
    def paint(image,frame):
        floor_y=frame.height*.89 if floor is None else floor
        center=frame.width*.48 if x is None else x
        stage(image,frame.t,theme='warm')
        lamp(image,tween(frame.t,0,fade,.1,1),x=center,y=y,floor=floor_y,spread=spread,pole=pole)
    return paint


def title_card(title,subtitle='',*,theme='plum',accent=GOLD,title_size=None,subtitle_size=None):
    """Return a centered title scene painter with a delayed subtitle."""
    def paint(image,frame):
        stage(image,frame.t,theme=theme)
        w,h=frame.width,frame.height
        size=title_size or min(w*.085,h*.138)
        sub=subtitle_size or min(w*.035,h*.052)
        say(image,frame.t,.04,w/2,h*.44,title,size,style='bold',c=accent,glow=True,duration=.42)
        if subtitle:
            say(image,frame.t,.38,w/2,h*.58,subtitle,sub,c=WHITE)
    return paint
