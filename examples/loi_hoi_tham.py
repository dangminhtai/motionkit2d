"""Three shots that use stock elements without modifying the library."""
from motionkit2d import Key, Scene, Track, Transition, Video, assets, draw, effects, layers, presets, tween

PHONE_POSITION=Track(Key(0,(219,290),'out'),Key(.65,(239,270)))


def intro_art(im,f):
    t=f.t
    draw.halo(im,686,340,177,148,'#EAA2A1',.16)
    draw.person(im,686,475,.98,color='#E8A1A6',has_heart=False)
    draw.say(im,t,.27,88,208,'Có những hôm,',45,align='left')
    draw.say(im,t,.66,88,273,'mình chỉ cần một câu.',43,align='left',style='bold',
             c=draw.GOLD,glow=True)


def chat_art(im,f):
    t=f.t
    x,y=PHONE_POSITION(t)
    phone=assets.phone_chat(t,(
        assets.Message('Hôm nay cậu ổn không?',.55),
        assets.Message('Chưa hẳn. Nhưng cảm ơn vì đã hỏi.',1.46,sent=True),
    ),name='Bạn thân')
    draw.halo(im,240,265,250,236,'#588F79',.18)
    assets.place_phone(im,phone,x,y,tilt=tween(t,0,.7,-12,-5),
                       amount=tween(t,0,.45,0,1),scale=.82)
    draw.say(im,t,.23,485,213,'Một lời hỏi thăm',46,align='left',style='bold',
             c=draw.MINT,glow=True)
    draw.say(im,t,1.43,485,279,'đủ để người ta mở lời.',35,align='left')
    effects.ripple(im,241,271,t,start=1.47,duration=.95,radii=(41,179),
                   count=2,opacity=.43)


def closing_art(im,f):
    t=f.t
    floor=468
    xs=tween(t,0,.86,(350,607),(425,535),ease='out')
    draw.halo(im,480,356,259,128,draw.PINK,.15)
    draw.person(im,xs[0],floor,.78,color=draw.PINK,has_heart=False)
    draw.person(im,xs[1],floor,.63,kind='male',color=draw.BLUE)
    cue=tween(t,.66,1.09,0,1)
    draw.heart(im,480,319,29*cue,c=draw.RED)
    effects.ripple(im,480,319,t,start=.71,duration=1.24,color=draw.PINK,
                   radii=(19,130),opacity=.55)
    draw.say(im,t,.12,480,130,'“Tớ vẫn ở đây.”',65,style='bold',c=draw.PINK,glow=True)
    effects.wash(im,'#05070A',tween(f.progress,.84,1))


VIDEO=Video((
    Scene('Dưới đèn',2.65,layers(presets.spotlight_painter(x=686,floor=475,spread=.75,pole=119),intro_art),still=1.65),
    Scene('Tin nhắn',3.15,layers(presets.stage_painter(theme='green',focus=(.29,.46)),chat_art),
          Transition('crossfade',.43),still=2.26),
    Scene('Ở bên nhau',3.0,layers(presets.stage_painter(theme='plum',floor=468,focus=(.5,.60)),closing_art),
          Transition('dip',.40,color='#060807'),still=1.36),
),width=960,height=540,fps=30)
