"""Spatial environment presets with inspectable props, anchors and walk areas."""
from . import draw
from .catalog import catalog
from .rig import Prop, Transform
from .layout import Rect
from .scene_graph import Node, SceneGraph


class Environment:
    def __init__(self,kind='bedroom',*,width=960,height=540,theme='neutral',time_of_day='day',weather='clear'):
        if kind not in {'bedroom','cafe','study','park','living_room','street'}:
            raise ValueError('Unknown environment')
        if theme not in {'neutral','neon','warm'} or time_of_day not in {'day','night'} or weather not in {'clear','rain'}:
            raise ValueError('Unknown environment style, time or weather')
        if width<=0 or height<=0: raise ValueError('Positive environment dimensions required')
        self.kind,self.width,self.height=kind,width,height
        self.theme,self.time_of_day,self.weather=theme,time_of_day,weather
        self.floor=height*.84
        self.anchors={'center':(width*.5,self.floor),'entry':(width*.12,self.floor)}
        self.walk_regions=(Rect(width*.05,self.floor-15,width*.9,30),)
        self.lighting={'ambient':.4 if time_of_day=='night' else 1,'accent':'#7AE3DD' if theme=='neon' else '#EDC995'}
        self.objects={}
        scale=min(width/960,height/540)
        def add(key,name,x,y):
            prop=Prop(catalog.get(name),transform=Transform(x,y,scale))
            self.objects[key]=prop
            return prop
        if kind=='bedroom':
            add('bed','home.bed',width*.52,self.floor-116*scale)
            self.anchors['bedside']=(width*.46,self.floor)
        elif kind in {'cafe','study'}:
            add('table','home.table',width*.53,self.floor-115*scale)
            add('chair','school.chair',width*.3,self.floor-146*scale)
        elif kind=='living_room': add('sofa','home.sofa',width*.52,self.floor-112*scale)
        if kind not in {'park','street'}:
            add('window','home.window',width*.13,height*.15)

    def anchor(self,name): return self.anchors[name]
    def object(self,name): return self.objects[name]

    def background(self,im,frame):
        night=self.time_of_day=='night'
        draw.gradient(im,'#111A2F' if night else '#C2DAE5','#283B59' if night else '#EFE8D8')
        d=draw.draw(im)
        draw.rect(d,0,self.floor,self.width,self.height-self.floor,0,'#37404E' if night else '#B9A994')
        if self.kind=='park':
            for x in (.15,.8):
                draw.line(d,[(self.width*x,self.floor),(self.width*x,self.height*.35)],'#796854',14)
                draw.oval(d,self.width*x,self.height*.32,self.width*.13,self.height*.22,'#457C67')
        if self.kind=='street':
            for i in range(5):
                draw.rect(d,i*self.width/5,self.height*.2,self.width*.18,self.floor-self.height*.2,0,'#51617A')
        if self.weather=='rain':
            for i in range(35):
                x=(i*137+frame.t*80)%self.width; y=(i*83+frame.t*260)%self.floor
                draw.line(d,[(x,y),(x-5,y+16)],'#9EB6CE',1)

    def foreground(self,im,frame):
        if self.theme=='neon':
            draw.line(draw.draw(im),[(0,self.floor),(self.width,self.floor)],self.lighting['accent'],2)

    def nodes(self,*,prefix='env'):
        return [Node(prefix+'.background',self.background,z_index=-100),
            *[Node(prefix+'.'+name,prop,z_index=-10 if name=='window' else 10) for name,prop in self.objects.items()],
            Node(prefix+'.foreground',self.foreground,z_index=100)]

    def __call__(self,im,frame): SceneGraph(self.nodes())(im,frame)


class Bedroom(Environment):
    def __init__(self,**kwargs): super().__init__('bedroom',**kwargs)

class Cafe(Environment):
    def __init__(self,**kwargs): super().__init__('cafe',**kwargs)

class Study(Environment):
    def __init__(self,**kwargs): super().__init__('study',**kwargs)

class Park(Environment):
    def __init__(self,**kwargs): super().__init__('park',**kwargs)

class LivingRoom(Environment):
    def __init__(self,**kwargs): super().__init__('living_room',**kwargs)

class Street(Environment):
    def __init__(self,**kwargs): super().__init__('street',**kwargs)
