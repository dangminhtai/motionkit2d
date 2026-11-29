"""Reusable procedural props with explicit semantic anchors."""
from . import draw
from .catalog import Asset


def phone(im, color, screen):
    d=draw.draw(im)
    draw.rect(d,0,0,80,160,12,color)
    draw.rect(d,6,12,68,132,6,screen)
    draw.line(d,[(30,152),(50,152)],'#BFCAD9',3,True)


def laptop(im, color, screen):
    d=draw.draw(im)
    draw.rect(d,8,0,144,90,6,color)
    draw.rect(d,15,7,130,75,2,screen)
    draw.polygon(d,[(8,90),(152,90),(160,106),(0,106)],color)


def bed(im, color, fabric):
    d=draw.draw(im)
    draw.rect(d,0,5,15,105,4,color)
    draw.rect(d,10,46,220,46,6,fabric)
    draw.rect(d,17,34,52,23,7,'#EEE8DE')
    for x in (8,215): draw.rect(d,x,88,10,28,2,color)


def table(im, color):
    d=draw.draw(im)
    draw.rect(d,0,0,180,13,4,color)
    for x in (12,156): draw.rect(d,x,10,12,105,2,color)


def sofa(im, color):
    d=draw.draw(im)
    draw.rect(d,10,0,190,80,15,color)
    draw.rect(d,0,45,210,55,10,color)
    draw.line(d,[(25,76),(185,76)],'#D0D1DC',3)
    for x in (20,180): draw.rect(d,x,96,10,16,2,'#58483E')


def window(im, color, glass):
    d=draw.draw(im)
    draw.rect(d,0,0,140,160,4,color)
    draw.rect(d,7,7,126,146,1,glass)
    draw.line(d,[(70,7),(70,153)],color,6)
    draw.line(d,[(7,80),(133,80)],color,6)


def book(im, color):
    d=draw.draw(im)
    draw.rect(d,0,0,60,80,3,color)
    draw.line(d,[(8,3),(8,77)],'#DAD6C6',3)
    draw.line(d,[(18,25),(48,25)],'#E9E6D9',3)


def cup(im, color):
    d=draw.draw(im)
    draw.oval(d,57,23,14,15,None,color,5)
    draw.rect(d,3,0,50,58,8,color)
    draw.oval(d,28,5,22,5,'#4C3025')


def bottle(im, color):
    d=draw.draw(im)
    draw.rect(d,15,0,20,20,3,'#BAC7D5')
    draw.rect(d,3,17,44,83,10,color)
    draw.rect(d,3,43,44,30,1,'#DCEDE5')


def gift(im, color, ribbon):
    d=draw.draw(im)
    draw.rect(d,0,18,80,65,2,color)
    draw.rect(d,32,18,16,65,0,ribbon)
    draw.line(d,[(8,8),(40,20),(72,8),(58,0),(40,20),(22,0),(8,8)],ribbon,5,True)


def letter(im, color):
    d=draw.draw(im)
    draw.rect(d,0,0,100,65,3,color)
    draw.line(d,[(0,0),(50,36),(100,0)],'#978A83',2)


def flower(im, color):
    d=draw.draw(im)
    draw.line(d,[(30,28),(30,100)],'#5F9E72',5,True)
    draw.polygon(d,[(30,70),(7,53),(15,78)],'#5F9E72')
    for x,y in ((15,18),(43,18),(15,40),(43,40)): draw.oval(d,x,y,13,13,color)
    draw.oval(d,29,29,10,10,'#F3C96A')


def bubble(im, color):
    d=draw.draw(im)
    draw.rect(d,0,0,150,65,14,color)
    draw.polygon(d,[(20,60),(15,82),(47,60)],color)
    for x in (45,75,105): draw.oval(d,x,32,4,4,'#596C83')


def mirror(im, color):
    d=draw.draw(im)
    draw.oval(d,40,60,38,58,color)
    draw.oval(d,40,60,31,51,'#B6D2E3')
    draw.line(d,[(22,80),(48,27)],'#E8F5FA',3)


def register_props(registry):
    specs=[
        ('electronics.phone',(80,160),{'grip':(40,110),'screen':(40,65)},phone,dict(color='#263449',screen='#85B7C9')),
        ('electronics.tablet',(80,160),{'grip':(40,110),'screen':(40,65)},phone,dict(color='#C2C8D4',screen='#5A718D')),
        ('electronics.laptop',(160,106),{'surface':(80,90)},laptop,dict(color='#788598',screen='#334C6D')),
        ('home.bed',(230,116),{'seat':(115,46),'bedside':(240,116)},bed,dict(color='#806853',fabric='#859AB3')),
        ('home.table',(180,115),{'surface':(90,0)},table,dict(color='#A98963')),
        ('home.sofa',(210,112),{'seat':(105,76)},sofa,dict(color='#827C9F')),
        ('home.window',(140,160),{'sill':(70,160)},window,dict(color='#BFC6CF',glass='#4F6A8C')),
        ('personal.book',(60,80),{'grip':(7,40)},book,dict(color='#B06E79')),
        ('food.cup',(74,60),{'grip':(65,23),'rim':(28,5)},cup,dict(color='#E1D5C0')),
        ('food.bottle',(50,100),{'grip':(25,55)},bottle,dict(color='#74B9CF')),
        ('gifts.box',(80,83),{'grip':(40,18)},gift,dict(color='#B47893',ribbon='#E9CA7A')),
        ('gifts.letter',(100,65),{'grip':(50,32)},letter,dict(color='#E8DBBC')),
        ('gifts.flower',(60,105),{'grip':(30,85)},flower,dict(color='#EBA0AA')),
        ('symbols.mirror',(80,120),{},mirror,dict(color='#BD9E6C')),
        ('ui.chat',(150,82),{'tail':(15,82)},bubble,dict(color='#D6E1EE')),
    ]
    for name,size,anchors,paint,defaults in specs:
        common={'center':(size[0]/2,size[1]/2),'bottom':(size[0]/2,size[1]),**anchors}
        registry.register(Asset(name,size,common,paint,defaults))
