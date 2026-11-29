"""Same procedural scene on Pillow and GPUCanvas; no external image assets."""
import math
from motionkit2d import Scene, Video, draw, effects, tween

W,H=1080,1920


def paint(im,f):
    t=f.time
    draw.gradient(im,'#080C16','#22344D',focus=(.65,.3))
    d=draw.draw(im)
    # Large translucent shapes exercise actual blending, not only video encoding.
    for i in range(18):
        x=540+430*math.sin(i*2.3+t*.35)
        y=890+730*math.cos(i*1.7+t*.27)
        r=130+(i%4)*65
        draw.oval(d,x,y,r,r,draw.rgba('#EC536B' if i%2 else '#6AB7D1',.035))
    for i in range(14):
        y=400+i*84
        wave=draw.cubic((-50,y),(260,y-120*math.sin(t+i)),
                        (790,y+120*math.cos(t+i)),(1130,y),45)
        draw.line(d,wave,draw.rgba('#AFBDD0',.1),1.5)
    draw.text(im,540,222,'MOTIONKIT 2D',66,style='bold')
    draw.text(im,540,310,'GPU rendering · v0.3',32)
    for i,(title,caption) in enumerate((('01  GPU CANVAS','Hình học và ghép lớp trên GPU'),
                                       ('02  GPU LANCZOS','Khử răng cưa ở độ phân giải 2×'),
                                       ('03  HARDWARE ENCODE','Tự chọn NVENC / QSV / CPU'))):
        y=670+i*280
        p=tween(t,.08+i*.18,.34+i*.18)
        xx=90-35*(1-p)
        draw.rect(d,xx,y,900,210,22,draw.rgba('#101928',.86),draw.rgba('#C6D2DE',.6),1.5)
        draw.text(im,xx+42,y+73,title,39,style='bold',align='left',amount=p)
        draw.text(im,xx+42,y+139,caption,30,align='left',amount=p)
    draw.text(im,540,1680,'Một source · hai backend',31)
    effects.wash(im,'#080C16',1-tween(t,0,.15))


VIDEO=Video([Scene('GPU showcase',2,paint,gpu_paint=paint)],width=W,height=H,fps=30)
