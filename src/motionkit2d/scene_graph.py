"""Optional scene graph painter; local transforms and opacity inherit per group."""
from dataclasses import dataclass, field
from math import ceil, floor, isfinite

from PIL import Image

from . import draw
from .rig import Transform, sample
from .layout import Rect


def compose(parent,child):
    x,y=parent.point((child.x,child.y))
    return Transform(x,y,parent.scale*child.scale,
        parent.rotation+(-child.rotation if parent.flip else child.rotation),parent.flip!=child.flip)


def inverse_point(transform,point):
    dx,dy=point[0]-transform.x,point[1]-transform.y
    # An inverse basis also handles reflections.
    a,b=transform.vector((1,0)); c,d=transform.vector((0,1))
    det=a*d-b*c
    return ((d*dx-c*dy)/det,(-b*dx+a*dy)/det)


def transformed(image,transform,target_size=None,output_xy=(0,0)):
    sx,sy=(v/draw.S for v in output_xy)
    origin=inverse_point(transform,(sx,sy))
    x=inverse_point(transform,(sx+1,sy)); y=inverse_point(transform,(sx,sy+1))
    matrix=(x[0]-origin[0],y[0]-origin[0],origin[0]*draw.S,
            x[1]-origin[1],y[1]-origin[1],origin[1]*draw.S)
    return image.convert('RGBa').transform(target_size or image.size,Image.Transform.AFFINE,matrix,
        resample=Image.Resampling.BICUBIC).convert('RGBA')


def screen_region(transform,bounds,size):
    points=[transform.point(bounds.anchor(u,v)) for u,v in ((0,0),(1,0),(0,1),(1,1))]
    left=max(0,floor(min(x for x,y in points)*draw.S)-4)
    top=max(0,floor(min(y for x,y in points)*draw.S)-4)
    right=min(size[0],ceil(max(x for x,y in points)*draw.S)+4)
    bottom=min(size[1],ceil(max(y for x,y in points)*draw.S)+4)
    return (left,top,right,bottom) if right>left and bottom>top else None


def local_view(transform, size, bounds=None):
    """Visible viewport in a painter's local design coordinates."""
    corners=(inverse_point(transform,(x,y)) for x in (0,size[0]/draw.S)
             for y in (0,size[1]/draw.S))
    points=tuple(corners)
    left=floor(min(x for x,y in points)); top=floor(min(y for x,y in points))
    right=ceil(max(x for x,y in points)); bottom=ceil(max(y for x,y in points))
    if bounds is not None:
        left=max(left,floor(bounds.x)-2); top=max(top,floor(bounds.y)-2)
        right=min(right,ceil(bounds.x+bounds.width)+2)
        bottom=min(bottom,ceil(bounds.y+bounds.height)+2)
    dimensions=(max(1,(right-left)*draw.S),max(1,(bottom-top)*draw.S))
    if dimensions[0]*dimensions[1]>64_000_000:
        raise ValueError('Visible local painter area exceeds 64 million pixels')
    return (left,top),dimensions


@dataclass
class Node:
    id: str
    content: object = None  # Drawable.draw(image,t), or painter(image,Frame)
    transform: object = Transform()
    visible: object = True
    opacity: object = 1
    z_index: float = 0
    parent: str | None = None
    bounds: Rect | None = None
    clip: Rect | None = None
    screen_space: bool = False
    effects: tuple = ()
    role: str = 'object'
    painter_mode: str = 'helpers'  # 'legacy' keeps a viewport-sized Pillow image.


class SceneGraph:
    def __init__(self,nodes=(),*,camera=None,gpu_native=False):
        self.nodes={}
        self.camera=camera
        self.gpu_native=gpu_native
        for node in nodes: self.add(node)
        self.validate()

    def add(self,node):
        if not isinstance(node,Node) or not isinstance(node.id,str) or not node.id or node.id in self.nodes:
            raise ValueError('Nodes need unique nonempty ids')
        self.nodes[node.id]=node
        return node

    def bind(self,id):
        """Drawable/anchor adapter including parent transforms, for attachments."""
        if id not in self.nodes: raise KeyError(id)
        return BoundNode(self,id)

    def validate(self):
        for node in self.nodes.values():
            if node.parent is not None and (not isinstance(node.parent,str) or not node.parent):
                raise ValueError('Parent must be a nonempty node id')
            if not isfinite(node.z_index): raise ValueError('z_index must be finite')
            if node.painter_mode not in {'helpers','legacy'}:
                raise ValueError('painter_mode must be helpers or legacy')
            if node.parent is not None and node.parent not in self.nodes:
                raise ValueError(f'Missing parent: {node.parent}')
            if node.screen_space and node.parent is not None:
                raise ValueError('screen_space is set on roots; children inherit it')
        state={}
        for node in self.nodes.values():
            path=[]; current=node.id
            while current is not None and state.get(current)!=2:
                if state.get(current)==1: raise ValueError('Scene graph cycle')
                state[current]=1;path.append(current)
                current=self.nodes[current].parent
            for item in path: state[item]=2

    def world_transform(self,id,t):
        self.validate()
        chain=[]; node=self.nodes[id]
        while node is not None:
            chain.append(node)
            node=self.nodes[node.parent] if node.parent else None
        tr=Transform()
        for node in reversed(chain): tr=compose(tr,sample(node.transform,t))
        return tr

    def world_bounds(self,id,t):
        node=self.nodes[id]
        b=node.bounds; tr=self.world_transform(id,t)
        if b is None:
            b=getattr(node.content,'bounds',None)
            if b is None: return None
            b=sample(b,t)
            if hasattr(node.content,'world_transform'): tr=compose(tr,node.content.world_transform(t))
        points=[tr.point(b.anchor(u,v)) for u,v in ((0,0),(1,0),(0,1),(1,1))]
        xs,ys=zip(*points)
        return Rect(min(xs),min(ys),max(xs)-min(xs),max(ys)-min(ys))

    def _subtree_region(self,node,frame,transform,children,size):
        """Conservative visible region; unknown painter/effect bounds use full frame."""
        if not sample(node.visible,frame.t) or sample(node.opacity,frame.t)==0:
            return ()
        if node.effects: return None
        region=()
        if node.content is not None:
            bounds=node.bounds
            content_transform=transform
            if bounds is None:
                bounds=getattr(node.content,'bounds',None)
                if bounds is None: return None
                bounds=sample(bounds,frame.t)
                if hasattr(node.content,'world_transform'):
                    content_transform=compose(transform,node.content.world_transform(frame.t))
            region=screen_region(content_transform,bounds,size) or ()
        for child in children[node.id]:
            child_transform=compose(transform,sample(child.transform,frame.t))
            part=self._subtree_region(child,frame,child_transform,children,size)
            if part is None: return None
            if part:
                region=(min(region[0],part[0]),min(region[1],part[1]),
                        max(region[2],part[2]),max(region[3],part[3])) if region else part
        return region

    def _render(self,node,image,frame,parent_transform,children,*,crop=True):
        if not sample(node.visible,frame.t): return
        opacity=sample(node.opacity,frame.t)
        if not isfinite(opacity) or not 0<=opacity<=1: raise ValueError('Node opacity must be in [0,1]')
        if opacity==0: return
        if node.content is None and not children[node.id]: return
        tr=compose(parent_transform,sample(node.transform,frame.t))
        direct=(opacity==1 and not node.clip and not node.effects
                and (node.content is None or
                     (not children[node.id] and not hasattr(node.content,'world_transform'))))
        if crop and not direct and node.content is None and children[node.id] and not node.effects:
            region=self._subtree_region(node,frame,tr,children,image.size)
            if region==(): return
            if region is not None:
                left,top,right,bottom=region
                piece=Image.new('RGBA',(right-left,bottom-top))
                shifted=compose(Transform(-left/draw.S,-top/draw.S),parent_transform)
                self._render(node,piece,frame,shifted,children,crop=False)
                draw.paste(image,piece,(left,top))
                return
        art=image if direct else Image.new('RGBA',image.size)
        if node.content is not None:
            if hasattr(node.content,'world_transform'):
                node.content.draw(art,frame.t,transform=compose(tr,node.content.world_transform(frame.t)))
            else:
                legacy=node.painter_mode=='legacy'
                region=screen_region(tr,node.bounds,image.size) if direct and node.bounds and not legacy else None
                if direct and node.bounds and region is None and not legacy: return
                origin,dimensions=((0,0),image.size) if legacy else local_view(
                    tr,image.size,node.bounds if region else None)
                local=Image.new('RGBA',dimensions)
                local._motionkit_origin=origin
                if hasattr(node.content,'draw'): node.content.draw(local,frame.t)
                else: node.content(local,frame)
                if region:
                    left,top,right,bottom=region
                    warped=transformed(local,compose(tr,Transform(*origin)),
                                       (right-left,bottom-top),(left,top))
                    draw.paste(art,warped,(left,top))
                else:
                    draw.paste(art,transformed(local,compose(tr,Transform(*origin)),image.size))
        for child in children[node.id]: self._render(child,art,frame,tr,children,crop=crop)
        if node.clip:
            b=node.clip
            mask=Image.new('L',art.size)
            from PIL import ImageDraw, ImageChops
            ImageDraw.Draw(mask).polygon([tuple(round(v*draw.S) for v in tr.point(b.anchor(u,v))) for u,v in ((0,0),(1,0),(1,1),(0,1))],fill=255)
            art.putalpha(ImageChops.multiply(art.getchannel('A'),mask))
        if node.effects:
            from .visual_effects import chain
            art=chain(*node.effects)(art,frame.t)
        if not direct: draw.paste(image,art,amount=opacity)

    def __call__(self,image,frame):
        self.validate()
        children={key:[] for key in self.nodes}
        children[None]=[]
        for node in self.nodes.values(): children[node.parent].append(node)
        for siblings in children.values(): siblings.sort(key=lambda node:node.z_index)
        roots=children[None]
        camera=sample(self.camera,frame.t)
        view=camera.transform(frame.width,frame.height) if camera is not None else Transform()
        for node in roots:
            if not node.screen_space: self._render(node,image,frame,view,children)
        for node in roots:
            if node.screen_space: self._render(node,image,frame,Transform(),children)

    def supports_gpu(self,frame):
        """Conservative capability check before executing any painter."""
        if not self.gpu_native: return False
        self.validate()
        for node in self.nodes.values():
            if not sample(node.visible,frame.t): continue
            content=node.content
            if (sample(node.opacity,frame.t)!=1 or node.clip or node.effects
                or (content is not None and not (hasattr(content,'world_transform')
                                                and hasattr(content,'draw')))):
                return False
        return True

    def paint_gpu(self,canvas,frame):
        if not self.supports_gpu(frame):
            raise ValueError('This graph requires CPU raster/upload for the selected frame')
        children={key:[] for key in self.nodes}
        children[None]=[]
        for node in self.nodes.values(): children[node.parent].append(node)
        for siblings in children.values(): siblings.sort(key=lambda node:node.z_index)
        camera=sample(self.camera,frame.t)
        view=camera.transform(frame.width,frame.height) if camera else Transform()
        def visit(node,parent):
            if not sample(node.visible,frame.t): return
            tr=compose(parent,sample(node.transform,frame.t))
            if node.content is not None:
                node.content.draw(canvas,frame.t,
                    transform=compose(tr,node.content.world_transform(frame.t)))
            for child in children[node.id]: visit(child,tr)
        for node in children[None]:
            if not node.screen_space: visit(node,view)
        for node in children[None]:
            if node.screen_space: visit(node,Transform())


@dataclass(frozen=True)
class BoundNode:
    graph: SceneGraph
    id: str

    def world_transform(self,t):
        node=self.graph.nodes[self.id]
        tr=self.graph.world_transform(self.id,t)
        return compose(tr,node.content.world_transform(t))

    def local_anchor(self,name,t):
        return self.graph.nodes[self.id].content.local_anchor(name,t)

    def anchor(self,name,t):
        return self.world_transform(t).point(self.local_anchor(name,t))
