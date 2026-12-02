"""Deterministic vector-style drawing and compositing primitives."""
import math as m
import random
from functools import lru_cache
from pathlib import Path
from unicodedata import normalize

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFilter, ImageFont

S = 2
WHITE, GRAY, MINT = '#ECEAE3', '#B7B9B2', '#65E595'
PINK, BLUE, YELLOW, RED = '#F294AF', '#98AFE2', '#F9C54C', '#FF405D'
GOLD, BRASS = '#F5CC69', '#CEC79A'
FONT_DIR = Path(__file__).resolve().parent / 'fonts'
FONT_REGISTRY = {}

def register_font(name,path):
    path=Path(path).resolve()
    if not name or name in {'regular','bold','sans'} or name in FONT_REGISTRY:
        raise ValueError('Font alias must be unique')
    ImageFont.truetype(str(path),16)  # Validate before publishing alias.
    FONT_REGISTRY[name]=path
    font.cache_clear()

def clamp(x):
    return max(0., min(1., x))

def ease(x):
    x = clamp(x)
    return x*x*(3-2*x)

def ramp(t, a, b):
    return ease((t-a)/(b-a))

def lerp(a, b, t):
    return a+(b-a)*t

@lru_cache(maxsize=1024)
def rgb(color):
    return ImageColor.getrgb(color)

def mix(a, b, t):
    return '#%02x%02x%02x' % tuple(round(lerp(x,y,t)) for x,y in zip(rgb(a),rgb(b)))

def rgba(c, a):
    return (*rgb(c), round(255*clamp(a)))

def px(points):
    return [(round(x*S), round(y*S)) for x,y in points]

def _origin(target):
    return getattr(target, '_motionkit_origin', (0, 0))

def _shift(points, target):
    ox, oy = _origin(target)
    return [(x-ox, y-oy) for x, y in points]

def box(x,y,rx,ry):
    return tuple(round(v*S) for v in (x-rx,y-ry,x+rx,y+ry))

def polygon(d, points, c):
    if getattr(d,'_motionkit_gpu',False):
        return d.polygon(points,c)
    d.polygon(px(_shift(points,d)), fill=c)

def oval(d,x,y,rx,ry,c,outline=None,width=1):
    if getattr(d,'_motionkit_gpu',False):
        return d.oval(x,y,rx,ry,c,outline,width)
    ox,oy=_origin(d)
    d.ellipse(box(x-ox,y-oy,rx,ry),fill=c,outline=outline,width=max(1,round(width*S)))

def line(d, points, c, width=1, round_ends=False):
    if getattr(d,'_motionkit_gpu',False):
        return d.line(points,c,width,round_ends)
    d.line(px(_shift(points,d)),fill=c,width=max(1,round(width*S)),joint='curve')
    if round_ends:
        for x,y in (points[0],points[-1]):
            oval(d,x,y,width/2,width/2,c)

def rect(d,x,y,w,h,r,c,outline=None,width=1):
    if getattr(d,'_motionkit_gpu',False):
        return d.rect(x,y,w,h,r,c,outline,width)
    ox,oy=_origin(d)
    d.rounded_rectangle(box(x-ox+w/2,y-oy+h/2,w/2,h/2),radius=round(r*S),fill=c,
                        outline=outline,width=max(1,round(width*S)))

def draw(im):
    if getattr(im,'_motionkit_gpu',False):
        return im
    painter=ImageDraw.Draw(im, 'RGBA') if im.mode == 'RGB' else ImageDraw.Draw(im)
    painter._motionkit_origin=_origin(im)
    return painter

def alpha(im, amount):
    return im.point(lambda x: round(x*clamp(amount)))

def paste(im, layer, xy=(0,0), amount=1):
    if getattr(im,'_motionkit_gpu',False):
        return im.paste(layer,xy,amount)
    ox,oy=_origin(im)
    xy=(xy[0]-round(ox*S),xy[1]-round(oy*S))
    if layer.mode != 'RGBA':
        layer = layer.convert('RGBA')
    mask = layer.getchannel('A')
    if amount < 1:
        mask = alpha(mask,amount)
    if im.mode == 'RGBA':
        if amount < 1:
            layer = layer.copy()
            layer.putalpha(mask)
        im.alpha_composite(layer, xy)
    else:
        im.paste(layer, xy, mask)

@lru_cache(maxsize=24)
def halo_asset(rx, ry, c):
    w,h = 2*rx*S+1, 2*ry*S+1
    y,x = np.ogrid[-1:1:complex(0,h),-1:1:complex(0,w)]
    values = np.maximum(0, np.exp(-4.6*(x*x+y*y))-.01)
    mask = Image.fromarray((values*255).astype('uint8'))
    layer = Image.new('RGBA',(w,h),rgb(c))
    layer.putalpha(mask)
    return layer

def halo(im, x,y,rx,ry,c,amount):
    rx,ry = max(1,round(rx)),max(1,round(ry))
    layer=halo_asset(rx,ry,c)
    paste(im,layer,(round((x-rx)*S),round((y-ry)*S)),amount)

THEMES = {
    'green': ('#07090B', '#0B2A22'),
    'warm': ('#07090B', '#191B15'),
    'plum': ('#09080D', '#26151F'),
    'blue': ('#06090F', '#1A2A49'),
}

@lru_cache(maxsize=12)
def _gradient(size, edge, center, focus):
    width,height = size
    y,x = np.ogrid[:height,:width]
    distance = ((x-width*focus[0])/(width*.61))**2 + ((y-height*focus[1])/(height*.71))**2
    weight = np.exp(-2.35*distance).astype('float32')
    low = np.asarray(rgb(edge), dtype='float32')
    high = np.asarray(rgb(center), dtype='float32')
    data = low+weight[:,:,None]*(high-low)
    dither = np.random.default_rng(17).uniform(-.6,.6,size[::-1]).astype('float32')
    return Image.fromarray(np.uint8(np.clip(np.rint(data+dither[:,:,None]),0,255)))

def gradient(im, edge, center, *, focus=(.5,.5)):
    """Fill the canvas with an elliptical radial gradient."""
    if getattr(im,'_motionkit_gpu',False):
        return im.gradient(edge,center,focus)
    im.paste(_gradient(im.size,edge,center,tuple(focus)))

@lru_cache(maxsize=32)
def _dust(seed,count):
    rng = random.Random(seed)
    return tuple((rng.random(),rng.random(),rng.uniform(.48,1.36),rng.uniform(0,m.tau),
                  rng.uniform(.13,.39),rng.randrange(6)==0) for _ in range(count))

def particles(im,t,*,seed=541,count=60,color='#B5D7B8',opacity=.8):
    """Draw deterministic drifting background particles at time t in seconds."""
    d = draw(im)
    w,h = (dimension/S for dimension in im.size)
    for x,y,r,phase,a,dash in _dust(seed,count):
        x = x*w+3.6*m.sin(phase+t*.43)
        y = y*h+2.4*m.cos(phase+t*.62)
        c = rgba(color,opacity*a*(.69+.31*m.sin(phase+t*1.02)))
        if dash:
            line(d,[(x-r,y+r),(x+r,y-r*.8)],c,.65)
        else:
            oval(d,x,y,r,r,c)

def stage(im,t,*,theme='green',floor=None,seed=541,dust=60,focus=(.5,.5)):
    """Paint a preset stage. floor is an optional y coordinate in design pixels."""
    gradient(im,*THEMES[theme],focus=focus)
    particles(im,t,seed=seed,count=dust,color='#D7C9A7' if theme=='warm' else '#B5D7B8')
    if floor is not None:
        floorline(im,'#90815D' if theme=='warm' else '#397760',.41,y=floor)

def floorline(im,c,a,*,y=512):
    d=draw(im)
    for index in range(-5,6):
        opacity=a*(.9 if index==0 else .14*m.exp(-abs(index)/2))
        line(d,[(0,y+index),(im.size[0]/S,y+index)],rgba(c,opacity),1)

@lru_cache(maxsize=100)
def font(size,style):
    faces = {'regular':'LiberationSerif-Regular.ttf','bold':'LiberationSerif-Bold.ttf',
             'sans':'LiberationSans-Regular.ttf'}
    path = FONT_DIR / faces[style] if style in faces else FONT_REGISTRY.get(style,Path(style))
    return ImageFont.truetype(str(path),max(1,round(size*S)))

@lru_cache(maxsize=128)
def text_asset(parts,size,style,tracking,glow):
    f=font(size,style)
    widths=[f.getlength(s)+max(0,len(s)-1)*tracking*S for s,c in parts]
    width=round(sum(widths))
    ascent,descent=f.getmetrics()
    pad=22*S
    layer=Image.new('RGBA',(max(1,width+2*pad),ascent+descent+2*pad))
    d=draw(layer)
    if glow:
        g=Image.new('RGBA',layer.size)
        gd=draw(g)
    x=pad
    for (value,c),advance in zip(parts,widths):
        glyphs=[(value,x)]
        if tracking:
            glyphs=[]
            cursor=x
            for char in value:
                glyphs.append((char,cursor))
                cursor+=f.getlength(char)+tracking*S
        for glyph,xx in glyphs:
            d.text((xx,pad+ascent),glyph,font=f,fill=c,anchor='ls')
            if glow:
                glow_color=glow if isinstance(glow,str) else c
                gd.text((xx,pad+ascent),glyph,font=f,fill=rgba(glow_color,.91),anchor='ls')
        x+=advance
    if glow:
        blurred=g.convert('RGBa').filter(ImageFilter.GaussianBlur(5.3*S)).convert('RGBA')
        blurred.putalpha(alpha(blurred.getchannel('A'),.86))
        layer=Image.alpha_composite(blurred,layer)
    return layer,width,pad,ascent

def text(im,x,y,value,size=36,*,c=WHITE,style='regular',align='center',amount=1,glow=False,tracking=0,focus=1):
    if getattr(im,'_motionkit_gpu',False):
        return im.text(x,y,value,size,c=c,style=style,align=align,amount=amount,
                       glow=glow,tracking=tracking,focus=focus)
    if amount<=.003:
        return
    parts=((value,c),) if isinstance(value,str) else tuple(value)
    parts=tuple((normalize('NFC',run),color) for run,color in parts)
    layer,w,pad,ascent=text_asset(parts,size,style,tracking,glow)
    if focus < .985:
        blur=8*(1-focus)
        if blur>.45:
            # Blur all channels in premultiplied space for a gradual focus pull.
            layer=layer.convert('RGBa').filter(ImageFilter.GaussianBlur(blur*S)).convert('RGBA')
    xx=x*S-pad-(w/2 if align=='center' else w if align=='right' else 0)
    yy=y*S-pad-ascent+size*.33*S
    paste(im,layer,(round(xx),round(yy)),amount)

def say(im,t,start,x,y,value,size=36,*,duration=.32,amount=1,**kwargs):
    progress=ramp(t,start,start+duration) if duration else float(t>=start)
    text(im,x,y,value,size,amount=amount*progress,focus=progress,**kwargs)

def heart(im,x,y,s,c=RED,cracked=False):
    d=draw(im)
    points=[]
    for i in range(76):
        a=2*m.pi*i/76
        xx=16*m.sin(a)**3/32
        yy=-(13*m.cos(a)-5*m.cos(2*a)-2*m.cos(3*a)-m.cos(4*a))/32
        points.append((x+s*xx,y+s*yy+s*.06))
    if not cracked:
        polygon(d,points,c)
        return
    def fragment(side,shift):
        # Clip the outline to each side of the central fracture.
        part=[p for p in points if (p[0]-x)*side >= -.1]
        if side<0:
            part=part[::-1]
        seam=[(x-.03*s,y+.52*s),(x+.07*s,y+.14*s),
              (x-.1*s,y-.015*s),(x+.04*s,y-.35*s)]
        if part[0][1] > part[-1][1]:
            seam=seam[::-1]
        polygon(d,[(a+shift,b) for a,b in part+seam],c)
    fragment(1,2)
    fragment(-1,-2)

def person(im,x,y,s=1,kind='female',color=PINK,pose=False,has_heart=True,hair=True,light=0):
    if light:
        halo(im,x,y-134*s,max(1,int(123*s)),max(1,int(158*s)),color,light)
    d=draw(im)
    def p(points):
        return [(x+a*s,y+b*s) for a,b in points]
    def stroke(points,w,c=color):
        line(d,p(points),c,w*s,True)
    def disc(a,b,rx,ry,c):
        oval(d,x+a*s,y+b*s,rx*s,ry*s,c)
    if kind=='male':
        disc(0,-275,18,18,color)
        stroke([(0,-258),(0,-242)],12)
        for dx in [-13,13]:
            stroke([(dx,-143),(dx,-10)],20)
        polygon(d,p([(-26,-249),(27,-250),(22,-141),(-20,-138)]),color)
        stroke([(-24,-243),(-37,-202),(-62,-151)] if pose else [(-24,-243),(-35,-203),(-41,-155)],14)
        stroke([(24,-245),(37,-202),(41,-156)],14)
        return
    if hair:
        disc(0,-194,20,21,'#39232D')
        stroke([(-17,-196),(-17,-175),(-20,-166)],3.5,'#39232D')
        stroke([(17,-196),(17,-175),(20,-166)],3.5,'#39232D')
        points=[(16*m.cos(m.pi*i/28),-194+16*m.sin(m.pi*i/28)) for i in range(29)]
        polygon(d,p(points),color)
    else:
        disc(0,-194,17,18,color)
    for dx in [-10,10]:
        stroke([(dx,-94),(dx,-3.5)],7)
    polygon(d,p([(-12,-176),(12,-176),(37,-90),(-37,-90)]),color)
    stroke([(-12,-172),(-22,-147),(-32,-126)],7)
    stroke([(12,-172),(26,-152),(61,-141)] if pose else [(12,-172),(22,-147),(32,-126)],7)
    if has_heart:
        heart(im,x,y-137*s,17*s)

@lru_cache(maxsize=1)
def beam():
    w,h=572*S,470*S
    yy,xx=np.ogrid[:h,:w]
    y=(yy/S-7)/449
    x=xx/S-286
    half=7+243*np.maximum(y,0)
    envelope=np.exp(-2.1*(x/half)**2)*np.clip((1.25-abs(x)/half)*2.7,0,1)
    power=np.clip(y*25,0,1)*np.clip((1.035-y)*29,0,1)
    mask=Image.fromarray((69*envelope*power*(1-.25*np.clip(y,0,1))).astype('uint8'))
    result=Image.new('RGBA',(w,h),rgb('#CFB879'))
    result.putalpha(mask.filter(ImageFilter.GaussianBlur(3*S)))
    return result

def lamp(im,amount=1,*,x=476,y=64,floor=512,pole=180,spread=1):
    """Draw a street lamp with a beam that reaches the supplied floor height."""
    if floor <= y or spread <= 0:
        raise ValueError('lamp requires floor > y and spread > 0')
    d=draw(im)
    line(d,[(x-pole,floor),(x-pole,y-7),(x,y-7)],'#36413F',4,True)
    rect(d,x-21,y-14,42,13,3,'#495050')
    light=beam()
    w=round(light.width*spread)
    h=round(light.height*(floor-y)/448)
    if (w,h)!=light.size:
        light=light.resize((max(1,w),max(1,h)),Image.Resampling.BILINEAR)
    paste(im,light,(round(x*S-light.width/2),round((y-7)*S)),amount)
    halo(im,x,floor-8,302*spread,42,'#BF9F59',.43*amount)
    halo(im,x,y+1,92,58,'#FFC775',.68*amount)
    oval(d,x,y,18.5,6,mix('#39352C','#FFF4CB',amount))
    floorline(im,'#9C8855',.34*amount,y=floor)

def cubic(p0,p1,p2,p3,n=92):
    return [tuple((1-q)**3*a+3*(1-q)**2*q*b+3*(1-q)*q*q*c+q**3*d
                  for a,b,c,d in zip(p0,p1,p2,p3))
            for q in np.linspace(0,1,n)]

def almond(x,y,half,height):
    return cubic((x-half,y),(x-half*.44,y-height*1.333),(x+half*.44,y-height*1.333),(x+half,y))+cubic(
        (x+half,y),(x+half*.44,y+height*1.333),(x-half*.44,y+height*1.333),(x-half,y))[1:]

iris_rng=random.Random(4490)
IRIS=[(iris_rng.uniform(-.013,.013),iris_rng.uniform(.34,.78),iris_rng.uniform(.8,1),
       iris_rng.uniform(.25,.9),iris_rng.randrange(4)) for _ in range(365)]

@lru_cache(maxsize=16)
def iris_asset(radius,green,title):
    r=radius
    layer=Image.new('RGBA',((2*r+4)*S,)*2)
    d=draw(layer)
    x=y=r+2
    dark=mix('#59331D','#17452C',green)
    bright=mix('#D9A44B','#82E36A',green)
    if title:
        dark,bright='#103126','#3D815C'
    for i in range(r,0,-1):
        q=i/r
        strength=.88*m.exp(-9*(q-.64)**2)*min(1,max(.13,(1-q)*14))
        oval(d,x,y,i,i,mix(dark,bright,strength))
    for i,(j,start,end,a,k) in enumerate(IRIS):
        theta=i*2*m.pi/len(IRIS)+j
        shade=mix(dark,bright,[.04,.3,.63,.92][k]*a)
        points=[(x+r*z*m.cos(theta+.027*m.sin(z*9+i)),y+r*z*m.sin(theta+.027*m.sin(z*9+i)))
                for z in np.linspace(start,end,6)]
        line(d,points,shade,.44+(i%7==0)*.6)
    oval(d,x,y,r,r,None,'#102018' if title else mix('#30251F','#10432C',green),2.6)
    return layer

def _eye_image(green,reflection):
    w,h=872,334
    x,y=436,167
    coords=almond(x,y,416,149)
    layer=Image.new('RGBA',(w*S,h*S))
    d=draw(layer)
    polygon(d,coords,mix('#BDB7A6','#C5D9BF',green))
    for i in range(1,11):
        poly=almond(x,y,415-i*3,147-i*2.7)
        polygon(d,poly,mix(mix('#BDB7A6','#C5D9BF',green),'#E4DFCF',i/12))
    if green>.04:
        for side in [-1,1]:
            for i in range(4):
                a=(x+side*(377-i*18),y+(i-1.5)*11)
                b=(x+side*(199+i*4),y+(i-1.5)*54)
                vein=cubic(a,(a[0]-side*95,a[1]+24), (b[0]+side*45,b[1]-26),b,25)
                line(d,vein,mix('#CFD8C2','#689479',.54*green),.8)
                ax,ay=vein[12]
                line(d,[(ax,ay),(ax+side*21,ay+(-1)**i*14),(ax+side*50,ay+(-1)**i*20)],
                     mix('#CFD8C2','#689479',.42*green),.65)
    iris=iris_asset(136,round(green*45)/45,False)
    paste(layer,iris,((x-138)*S,(y-138)*S))
    pupil_height=lerp(64,116,green)
    pupil_half=lerp(64,25,green)
    slit=[]
    for i in range(100):
        angle=i*m.tau/100
        vert=m.sin(angle)
        side=m.cos(angle)*(1-abs(vert)*green*.58)
        slit.append((x+pupil_half*side,y+pupil_height*vert))
    polygon(d,slit,'#09110D')
    oval(d,x-lerp(29,8,green),y-lerp(30,55,green),lerp(10,5,green),lerp(10,13,green),'#F3F4DF')
    if reflection and green<.86:
        person(layer,x-9,y+25,.145,color=mix('#DBB9A5','#0B140E',green),has_heart=False,hair=False)
        person(layer,x+10,y+25,.13,kind='male',color=mix('#C7C7B2','#0B140E',green))
    line(d,coords+[coords[0]],mix('#232C26','#69DA92',green),3)
    return layer

@lru_cache(maxsize=12)
def _cached_eye(green,reflection):
    return _eye_image(green,reflection)

def eye(im,x,y,*,scale=1,opening=1,green=0,opacity=1,reflection=False):
    """Composite the geometric eye. opening and green range from 0 to 1."""
    if scale <= 0 or opening <= 0 or opacity <= 0:
        return
    shade=round(clamp(green)*36)/36
    layer=_cached_eye(shade,reflection)
    size=(max(1,round(layer.width*scale)),max(1,round(layer.height*scale*clamp(opening))))
    if size!=layer.size:
        layer=layer.resize(size,Image.Resampling.LANCZOS)
    paste(im,layer,(round(x*S-layer.width/2),round(y*S-layer.height/2)),opacity)

