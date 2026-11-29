"""Silhouettes, interface props and depth-sorted snake geometry."""
import math as m
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from PIL import Image

from .draw import (S, BRASS, GRAY, WHITE, clamp, cubic, draw, font, halo, heart, lerp,
                   line, mix, oval, paste, polygon, ramp, rect, text)

SNAKE, SCALE_LIGHT, SCALE_DARK = '#45BF68', '#A0EE94', '#248D44'

def snake_geometry(sample,count=221):
    if count<2:
        raise ValueError('a snake path requires at least two samples')
    path=[]
    for i in range(count):
        u=i/(count-1)
        x,y,z=sample(u)
        a,b,_=sample(max(0,u-.002))
        c,d,_=sample(min(1,u+.002))
        tangent=m.atan2(d-b,c-a)
        path.append((x,y,z,tangent,u))
    return path

def snake(im,path,*,width=9,progress=1,depth=None,t=0,darkness=0):
    if progress<=0:
        return
    d=draw(im)
    pigment=mix(SNAKE,'#338E51',.46 if depth is False else 0)
    body=mix(pigment,'#101D14',darkness)
    edge=mix('#173D2B','#09110C',darkness)
    points=[p for p in path if p[4]<=progress+.00001]
    if len(points)<2:
        return
    def visible(point):
        return depth is None or (point[2]>=0)==depth
    def radius(p):
        return width*(.025+.975*p[4]**.69)
    def strip(section):
        for extra,col in [(1.25,edge),(0,body)]:
            left,right=[],[]
            for p in section:
                x,y,_,angle,_=p
                r=radius(p)+extra
                nx,ny=-m.sin(angle)*r,m.cos(angle)*r
                left.append((x+nx,y+ny))
                right.append((x-nx,y-ny))
            polygon(d,left+right[::-1],col)
        for i,p in enumerate(section):
            if round(p[4]*(len(path)-1))%4!=1:
                continue
            x,y,_,angle,u=p
            r=radius(p)
            for j,side in enumerate([-.58,-.065,.52]):
                k=round(u*len(path))*3+j
                wobble=.38*m.sin(k*31.17)
                tilt=side+wobble*.23
                xx=x-m.sin(angle)*r*tilt+m.cos(angle)*wobble*3
                yy=y+m.cos(angle)*r*tilt+m.sin(angle)*wobble*3
                spot=max(.45,min(1.7,r*(.134+.06*m.cos(k*15.71))))
                oval(d,xx,yy,spot,spot,mix(SCALE_LIGHT if (k+j)%4<2 else SCALE_DARK,'#132318',darkness))
    start=None
    for i,p in enumerate(points):
        if visible(p):
            if start is None:
                start=max(0,i-1)
        elif start is not None:
            strip(points[start:i+1])
            start=None
    if start is not None:
        strip(points[start:])
    head=points[-1]
    if not visible(head) or progress<.06:
        return
    x,y,_,angle,u=head
    r=radius(head)
    def at(a,b):
        co,si=m.cos(angle),m.sin(angle)
        return x+co*a-si*b,y+si*a+co*b
    if (t*1.23+.29)%1>.49:
        tip=1.3*r+10
        for side in [-1,1]:
            line(d,[at(r,0),at(tip-4,0),at(tip,side*3.4)],mix('#E34B5C','#34181E',darkness),1.5,True)
    crown=[at(1.43*r*m.cos(a),1.17*r*m.sin(a)) for a in np.linspace(0,2*m.pi,45)]
    polygon(d,crown,edge)
    polygon(d,[at(1.30*r*m.cos(a),1.04*r*m.sin(a)) for a in np.linspace(0,2*m.pi,45)],body)
    for side in [-1,1]:
        xx,yy=at(r*.49,side*r*.62)
        eye=max(1,r*.24)
        oval(d,xx,yy,eye,eye,mix('#F4CB5A','#514B29',darkness))
        oval(d,xx,yy,eye*.41,eye*.61,'#111915')
    for a,b in [(-.55,-.25),(-.47,.22),(.08,0)]:
        xx,yy=at(a*r,b*r)
        oval(d,xx,yy,max(.55,r*.13),max(.55,r*.13),mix('#7ADD80','#16291D',darkness))

def crawl(head,y,length,t,waves=3.7):
    return snake_geometry(lambda u:(head+(1-u)*length,y+(3+8*m.sin(m.pi*u)**.65 if 0<=u<=1 else 3)*
        m.sin((1-u)*waves*2*m.pi-t*8),1))

def coil(cx,bottom,top,rx,ry,turns,t,*,end_forward=True):
    finish=m.pi/2+.06 if end_forward else m.pi-.25
    start=finish-2*m.pi*turns
    def sample(u):
        theta=start+u*2*m.pi*turns
        # Flatten the final neck so its head points left in screen space.
        neck=ramp(u,.945,1)
        r=rx*(.89+.11*m.sin(m.pi*clamp(u))+.017*m.cos(t*3.1+u*9))
        x=cx+r*m.cos(theta)-neck*rx*.07
        y=lerp(bottom,top,u)+ry*m.sin(theta)*(1-.66*neck)
        return x,y,m.sin(theta)
    return snake_geometry(sample)

def coil_at(im,path,prop,*,width=9,progress=1,darkness=0,t=0):
    snake(im,path,width=width,progress=progress,depth=False,t=t,darkness=darkness)
    prop()
    snake(im,path,width=width,progress=progress,depth=True,t=t,darkness=darkness)

def orbit(cx,cy,rx,ry,start,span):
    return snake_geometry(lambda u:(cx+rx*m.cos(start+span*u),cy+ry*m.sin(start+span*u),1))

@lru_cache(maxsize=1)
def phone_shell():
    layer=Image.new('RGBA',(296*S,534*S))
    d=draw(layer)
    rect(d,13,12,270,510,25,'#111B1A','#566661',1.5)
    rect(d,20,19,256,496,19,'#101D1A','#263931',1)
    line(d,[(112,504),(184,504)],'#52635C',2.4,True)
    return layer

def phone_base():
    return phone_shell().copy()

def phone_text(im,x,y,label,size=14,**kw):
    text(im,x,y,label,size,style='sans',align='left',**kw)

@dataclass(frozen=True)
class Message:
    text: str
    at: float = 0
    sent: bool = False

def _wrap(value, face, width):
    lines = []
    for paragraph in value.split('\n'):
        current=''
        for char in paragraph:
            if current and face.getlength(current+char)>width*S:
                split=current.rfind(' ')
                if split>0:
                    lines.append(current[:split])
                    current=current[split+1:]
                else:
                    lines.append(current)
                    current=''
            current+=char
        lines.append(current.strip())
    return lines

def _shorten(value,face,width):
    if face.getlength(value)<=width*S:
        return value
    while face.getlength(value+'…')>width*S:
        value=value[:-1]
    return value.rstrip()+'…'

def phone_chat(t,messages,*,name='Tin nhắn',avatar='#D8AE54'):
    """Build a chat phone. New messages appear at their local time in seconds."""
    layer=phone_base()
    d=draw(layer)
    line(d,[(43,66),(36,73),(43,80)],'#C5D1CA',1.6,True)
    oval(d,65,73,13,13,avatar)
    phone_text(layer,86,71,_shorten(name,font(16,'sans'),174),16)
    line(d,[(25,100),(271,100)],'#253830',1)
    face=font(13,'sans')
    bubbles=[]
    for message in messages:
        if t<message.at:
            continue
        lines=_wrap(message.text,face,200)
        if len(lines)>20:
            lines=lines[:19]+['…']
        width=max(face.getlength(row)/S for row in lines)+20
        height=max(31,len(lines)*17+12)
        bubbles.append((message,lines,width,height))
    used=0
    visible=[]
    for bubble in reversed(bubbles):
        if used+bubble[3]>371:
            break
        visible.append(bubble)
        used+=bubble[3]+9
    y=115
    for message,lines,width,height in reversed(visible):
        strength=ramp(t,message.at,message.at+.22)
        chip='#315A80' if message.sent else '#273733'
        x=260-width if message.sent else 36
        rect(d,x,y,width,height,11,mix('#101D1A',chip,strength))
        for i,row in enumerate(lines):
            phone_text(layer,x+10,y+13+17*i,row,13,c=mix('#101D1A',WHITE,strength))
        y+=height+9
    return layer

@lru_cache(maxsize=1)
def sunset():
    w,h=232,236
    layer=Image.new('RGB',(w*S,h*S))
    d=draw(layer)
    for y in range(h*S):
        q=y/(h*S-1)
        c=mix('#F6C97C','#BB683E',q/.58) if q<.58 else mix('#BB683E','#472C2C',(q-.58)/.42)
        d.line([(0,y),(w*S,y)],fill=c)
    halo(layer,150,72,112,95,'#FFD58A',.6)
    oval(d,147,73,31,30,'#F4BB73')
    ridge=[(x,153+9*m.sin(x/34)+9*m.cos(x/66)) for x in range(0,w+1,2)]
    polygon(d,ridge+[(w,h),(0,h)],'#704238')
    front=[(x,183+10*m.cos(x/41)+6*m.sin(x/17)) for x in range(0,w+1,2)]
    polygon(d,front+[(w,h),(0,h)],'#503437')
    c='#272126'
    oval(d,108,123,14,17,c)
    hair=cubic((95,120),(90,137),(91,155),(78,181),36)+cubic((78,181),(100,190),(122,169),(121,131),36)
    polygon(d,hair,c)
    polygon(d,[(101,134),(113,133),(114,158),(123,183),(133,236),(84,236),(94,186),(96,152)],c)
    line(d,[(112,152),(138,139),(159,112),(169,102)],c,8,True)
    line(d,[(99,154),(86,180),(82,205)],c,7,True)
    mask=Image.new('L',layer.size)
    rect(draw(mask),0,0,w-.5,h-.5,9,255)
    layer.putalpha(mask)
    return layer

def phone_feed(*,time='04:51',header='Bảng tin',author='Bạn bè',caption='',reaction='',picture=None):
    """Build a phone feed with caller-supplied text and an optional PIL image."""
    layer=phone_base()
    d=draw(layer)
    phone_text(layer,36,49,_shorten(time,font(27,'sans'),218),27)
    phone_text(layer,36,80,_shorten(header,font(13,'sans'),218),13,c=GRAY)
    line(d,[(26,105),(269,105)],'#2A3934',1)
    oval(d,51,132,12,12,'#DFB855')
    phone_text(layer,72,131,_shorten(author,font(16,'sans'),186),16)
    for i,row in enumerate(_wrap(caption,font(14,'sans'),222)[:2]):
        phone_text(layer,36,158+i*17,row,14)
    art=sunset() if picture is None else picture.convert('RGBA').resize((232*S,236*S),Image.Resampling.LANCZOS)
    paste(layer,art,(32*S,190*S))
    if reaction:
        row=_shorten(reaction,font(13,'sans'),180)
        width=font(13,'sans').getlength(row)/S+42
        rect(d,34,444,width,32,15,'#272F2C','#415049',.7)
        heart(layer,51,460,14)
        phone_text(layer,65,460,row,13)
    return layer

def place_phone(im,layer,x,y,tilt=0,amount=1,*,scale=1):
    from .effects import sprite
    sprite(im,layer,x,y,scale=scale,rotation=tilt,opacity=amount)

def full_lemon(im,x,y,s):
    if s<.005:
        return
    d=draw(im)
    def p(points):
        return [(x+a*s,y+b*s) for a,b in points]
    outline=cubic((-113,0),(-94,-9),(-71,-73),(9,-63),38)
    outline+=cubic((9,-63),(69,-62),(84,-18),(109,-8),38)
    outline+=cubic((109,-8),(119,4),(101,12),(94,16),20)
    outline+=cubic((94,16),(57,75),(-34,78),(-79,41),35)
    outline+=cubic((-79,41),(-100,17),(-123,11),(-113,0),25)
    polygon(d,p(outline),'#E6AC32')
    oval(d,x,y-2*s,98*s,61*s,'#EDBB3D')
    oval(d,x-6*s,y-8*s,88*s,49*s,'#F8C94B')
    highlight=cubic((-79,-14),(-63,-44),(-20,-57),(13,-49),30)
    highlight+=cubic((13,-49),(-18,-43),(-48,-24),(-79,-14),30)
    polygon(d,p(highlight),'#FFE591')

def lemon_slice(im,x,y,rx,ry,phase=0):
    if rx<.8 or ry<.8:
        return
    d=draw(im)
    oval(d,x,y,rx,ry,'#DFA632','#F5CC55',1)
    oval(d,x,y,rx*.918,ry*.922,'#FFF2BB')
    oval(d,x,y,rx*.80,ry*.814,'#F6CA60')
    for i in range(8):
        a=phase+i*m.tau/8
        b=a+m.tau/8-.061
        sector=[(x+rx*.075*m.cos((a+b)/2),y+ry*.075*m.sin((a+b)/2))]
        sector.extend((x+rx*.79*m.cos(theta),y+ry*.808*m.sin(theta)) for theta in np.linspace(a+.024,b,22))
        polygon(d,sector,['#FAD271','#F6C454','#F8CB60','#FFD77F'][i%4])
        line(d,[(x,y),(x+rx*.815*m.cos(a),y+ry*.825*m.sin(a))],'#FFF1B9',1.55,True)
    oval(d,x,y,rx*.065,ry*.066,'#FFF2BD')

def capsule(im,x,y,w,h,value,*,fill='#2D4A3B',stroke='#517664',c=WHITE,size=15):
    rect(draw(im),x-w/2,y-h/2,w,h,h/2,fill,stroke,.7)
    text(im,x,y-.6,value,size,style='sans',c=c)


def balance(im,x,floor,*,scale=1,tilt=13):
    """Draw a two-pan balance. Return the left and right pan anchors."""
    if scale<=0:
        raise ValueError('balance scale must be positive')
    d=draw(im)
    pivot=floor-324*scale
    theta=m.radians(tilt)
    dx=260*scale*m.cos(theta)
    dy=260*scale*m.sin(theta)
    ends=[(x-dx,pivot-dy),(x+dx,pivot+dy)]
    polygon(d,[(x-7*scale,pivot),(x+7*scale,pivot),
               (x+10*scale,floor-18*scale),(x-10*scale,floor-18*scale)],'#A6A27F')
    polygon(d,[(x-8*scale,floor-29*scale),(x+8*scale,floor-29*scale),
               (x+58*scale,floor),(x-58*scale,floor)],'#A8A280')
    line(d,ends,BRASS,6*scale,True)
    oval(d,x,pivot,11*scale,11*scale,'#444839',BRASS,2*scale)
    anchors=[]
    for arm_x,arm_y in ends:
        pan=arm_y+136*scale
        line(d,[(arm_x-78*scale,pan),(arm_x,arm_y),(arm_x+78*scale,pan)],BRASS,scale)
        oval(d,arm_x,pan,82*scale,9*scale,'#817D60','#D3CC9F',1.2*scale)
        oval(d,arm_x,pan-2*scale,78*scale,4*scale,'#404738')
        anchors.append((arm_x,pan-4*scale))
    return tuple(anchors)
