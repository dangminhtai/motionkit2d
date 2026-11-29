"""Custom transitions receive previous/current PIL images and eased progress."""
from math import hypot
from PIL import Image, ImageDraw

_CUSTOM={}


def register_transition(name,callback):
    if not name or name in transition_names() or not callable(callback):
        raise ValueError('Transition needs a unique name and callable')
    _CUSTOM[name]=callback
    return callback


def transition_names():
    return ('crossfade','dip','slide','wipe','iris','push','match_zoom','glitch',*_CUSTOM)


def combine(name,previous,current,p):
    if p<=0: return previous.copy()
    if p>=1: return current.copy()
    if name in _CUSTOM:
        result=_CUSTOM[name](previous.copy(),current.copy(),p)
        if not isinstance(result,Image.Image) or result.size!=previous.size or result.mode!=previous.mode:
            raise ValueError('Custom transition must preserve size and mode')
        return result
    if name=='push':
        shift=round(previous.height*p); result=Image.new(previous.mode,previous.size)
        result.paste(previous,(0,-shift)); result.paste(current,(0,previous.height-shift))
        return result
    if name in {'wipe','iris'}:
        mask=Image.new('L',previous.size); d=ImageDraw.Draw(mask)
        if name=='wipe': d.rectangle((0,0,round(previous.width*p),previous.height),fill=255)
        else:
            radius=hypot(previous.width,previous.height)*p/2
            x,y=previous.width/2,previous.height/2
            d.ellipse((x-radius,y-radius,x+radius,y+radius),fill=255)
        return Image.composite(current,previous,mask)
    if name=='match_zoom':
        def zoom(image,factor):
            w,h=image.size; nw,nh=round(w/factor),round(h/factor)
            return image.crop(((w-nw)//2,(h-nh)//2,(w+nw)//2,(h+nh)//2)).resize(image.size,Image.Resampling.BICUBIC)
        return Image.blend(zoom(previous,1+p),zoom(current,2-p),p)
    if name=='glitch':
        result=Image.blend(previous,current,p)
        # No RNG or state: repeatable discontinuous scanline displacement.
        for y in range(0,previous.height,16):
            band=result.crop((0,y,previous.width,min(y+8,previous.height)))
            result.paste(band,(round(15*(1-p)*((y//16+int(p*31))%3-1)),y))
        return result
    raise ValueError(f'Unknown transition: {name}')
