"""Inspectable asset registry. Projects may register their own namespaced props."""
from dataclasses import dataclass, field

from . import draw


@dataclass(frozen=True)
class Asset:
    name: str
    size: tuple
    anchors: dict
    paint: object
    defaults: dict = field(default_factory=dict)
    description: str = ''


class Registry:
    def __init__(self):
        self._assets={}

    def register(self,asset):
        from math import isfinite
        if '.' not in asset.name or asset.name in self._assets:
            raise ValueError('Asset needs a unique package.name')
        if len(asset.size)!=2 or any(type(v) is not int or v<=0 for v in asset.size):
            raise ValueError('Asset size must be positive')
        if not callable(asset.paint) or any(len(p)!=2 or not all(isfinite(v) for v in p) for p in asset.anchors.values()):
            raise ValueError('Asset needs a painter and finite 2D anchors')
        self._assets[asset.name]=asset
        return asset

    def get(self,name):
        return self._assets[name]

    def describe(self):
        return [dict(name=a.name,package=a.name.rsplit('.',1)[0],size=a.size,
                     anchors=a.anchors,parameters=a.defaults,description=a.description,
                     usage=f"Prop(catalog.get('{a.name}'), transform=Transform(x=100, y=100))")
                for a in self._assets.values()]


def chair(im, wood, metal):
    d=draw.draw(im)
    draw.rect(d,9,4,64,63,8,wood)
    draw.rect(d,16,13,50,43,4,'#D8B588')
    for x in (15,69):
        draw.line(d,[(x,64),(x-3,142)],metal,7,True)
    draw.rect(d,3,68,78,12,4,wood)
    draw.line(d,[(10,118),(69,118)],metal,3)


def backpack(im, color, pocket):
    d=draw.draw(im)
    draw.line(d,[(17,18),(17,6),(33,6),(33,18)],'#233B50',5,True)
    draw.rect(d,3,17,44,56,10,color)
    draw.rect(d,10,42,30,24,6,pocket)
    draw.line(d,[(13,48),(36,48)],'#EBC584',2)
    draw.line(d,[(12,23),(12,34)],'#DCE9EA',2)


def board(im, color, frame):
    d=draw.draw(im)
    draw.rect(d,0,0,360,140,7,frame)
    draw.rect(d,8,8,344,120,3,color)
    draw.text(im,180,49,'LỚP HỌC',26,c='#D5E8D8',style='sans')
    draw.line(d,[(58,83),(302,83)],'#99B9AA',1.5)
    draw.text(im,180,105,'Mỗi ngày, một điều mới',14,c='#D5E8D8',style='sans')


catalog=Registry()
catalog.register(Asset('school.chair',(84,146),{'seat':(42,68),'feet':(42,146)},chair,
                       dict(wood='#B98555',metal='#415460'),'Chair; seat is top surface'))
catalog.register(Asset('school.backpack',(50,76),{'handle':(25,6),'bottom':(25,73)},backpack,
                       dict(color='#D58A57',pocket='#B96C43'),'Backpack held by handle'))
catalog.register(Asset('school.board',(360,140),{'center':(180,70)},board,
                       dict(color='#244E47',frame='#BB966B'),'Classroom chalkboard'))

from .props import register_props
register_props(catalog)
