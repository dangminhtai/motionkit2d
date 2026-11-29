"""Registerable image effect chains. Effects return a same-sized PIL image."""
from math import sin
from PIL import Image, ImageChops, ImageFilter, ImageEnhance
import numpy as np

from . import draw


class EffectRegistry:
    def __init__(self): self.effects={}
    def register(self,name,effect):
        if not name or name in self.effects or not callable(effect): raise ValueError('Effect needs a unique name and callable')
        self.effects[name]=effect
        return effect
    def create(self,name,**parameters):
        from inspect import signature
        effect=self.effects[name]
        signature(effect).bind(None,0,**parameters)
        return lambda image,t:effect(image,t,**parameters)


def chain(*effects):
    def apply(image,t):
        for effect in effects:
            output=effect(image,t)
            if not isinstance(output,Image.Image) or output.size!=image.size: raise ValueError('Effect changed canvas size')
            image=output
        return image
    return apply


def blur(image,t,*,radius=2):
    if radius<0: raise ValueError('Blur radius must be nonnegative')
    mode=image.mode
    return image.convert('RGBa').filter(ImageFilter.GaussianBlur(radius*draw.S)).convert(mode) if mode=='RGBA' else image.filter(ImageFilter.GaussianBlur(radius*draw.S))


def shake(image,t,*,amplitude=3,frequency=20):
    x=round(amplitude*draw.S*sin(t*frequency)); y=round(amplitude*draw.S*sin(t*frequency*1.31))
    result=Image.new(image.mode,image.size)
    result.paste(image,(x,y))
    return result


def pulse(image,t,*,amount=.15,frequency=2):
    return ImageEnhance.Brightness(image).enhance(1+amount*sin(t*frequency*6.283185307))


def chromatic(image,t,*,offset=2):
    rgb=image.convert('RGB'); r,g,b=rgb.split()
    output=Image.merge('RGB',(ImageChops.offset(r,round(offset*draw.S),0),g,ImageChops.offset(b,-round(offset*draw.S),0)))
    if image.mode=='RGBA': output.putalpha(image.getchannel('A'))
    return output


def vignette(image,t,*,amount=.5):
    if not 0<=amount<=1: raise ValueError('Vignette amount in [0,1]')
    y,x=np.ogrid[-1:1:complex(image.height),-1:1:complex(image.width)]
    mask=np.clip(1-amount*(x*x+y*y)/2,0,1)
    data=np.asarray(image).copy()
    data[:,:,:3]=(data[:,:,:3]*mask[:,:,None]).astype('uint8')
    return Image.fromarray(data)


effects_registry=EffectRegistry()
for _name,_effect in dict(blur=blur,shake=shake,pulse=pulse,chromatic=chromatic,vignette=vignette).items():
    effects_registry.register(_name,_effect)


def wave(image,t,*,amplitude=5,wavelength=80,speed=2):
    if wavelength<=0: raise ValueError('Positive wavelength required')
    data=np.asarray(image); output=np.zeros_like(data)
    for y in range(image.height):
        shift=round(amplitude*draw.S*sin(y/(wavelength*draw.S)*6.283+t*speed))
        if shift>=0 and shift<image.width: output[y,shift:]=data[y,:image.width-shift]
        elif -image.width<shift<0: output[y,:shift]=data[y,-shift:]
    return Image.fromarray(output)


def glow(image,t,*,radius=5,amount=.5):
    if radius<0 or not 0<=amount<=1: raise ValueError('Invalid glow')
    source=image.convert('RGBA')
    halo=blur(source,t,radius=radius)
    halo.putalpha(halo.getchannel('A').point(lambda v:round(v*amount)))
    return Image.alpha_composite(halo,source).convert(image.mode)


def color_grade(image,t,*,saturation=1,contrast=1,brightness=1):
    if min(saturation,contrast,brightness)<0: raise ValueError('Nonnegative grade controls required')
    result=ImageEnhance.Color(image).enhance(saturation)
    return ImageEnhance.Brightness(ImageEnhance.Contrast(result).enhance(contrast)).enhance(brightness)


def reveal(image,t,*,progress=1):
    from PIL import ImageDraw
    output=image.convert('RGBA'); mask=Image.new('L',image.size)
    ImageDraw.Draw(mask).rectangle((0,0,round(image.width*max(0,min(1,progress))),image.height),fill=255)
    if progress<=0: mask.paste(0,(0,0,*mask.size))
    output.putalpha(ImageChops.multiply(output.getchannel('A'),mask))
    return output if image.mode=='RGBA' else Image.composite(image,Image.new(image.mode,image.size),mask)


for _name,_effect in dict(wave=wave,glow=glow,color_grade=color_grade,reveal=reveal).items():
    effects_registry.register(_name,_effect)
