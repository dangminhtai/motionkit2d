"""Optional OpenGL renderer. Importing MotionKit2D never requires ModernGL.

Raster operations stay on the GPU until the final RGB readback for FFmpeg.
Fonts are rasterized once by Pillow, then cached as premultiplied textures.
"""
from collections import OrderedDict
from functools import lru_cache
import math
import sys

import numpy as np
from PIL import Image, ImageColor

from . import draw
from .timeline import Frame


class GPUUnavailable(RuntimeError):
    """The optional GPU backend could not initialize."""


def _color(value):
    if isinstance(value,str):
        value=ImageColor.getcolor(value,'RGBA')
    if len(value)==3:
        value=(*value,255)
    return tuple(v/255 for v in value)


_VERTEX = '''#version 330
in vec2 position;
in vec4 color;
uniform vec2 extent;
out vec4 pigment;
void main() {
    gl_Position=vec4(position.x/extent.x*2.0-1.0,1.0-position.y/extent.y*2.0,0,1);
    pigment=color;
}'''
_SOLID = '''#version 330
in vec4 pigment;
out vec4 result;
void main() { result=vec4(pigment.rgb*pigment.a,pigment.a); }'''
_QUAD_VERTEX = '''#version 330
in vec2 position;
in vec2 texcoord;
uniform vec2 extent;
out vec2 uv;
void main() {
    gl_Position=vec4(position.x/extent.x*2.0-1.0,1.0-position.y/extent.y*2.0,0,1);
    uv=texcoord;
}'''
_SPRITE = '''#version 330
uniform sampler2D image;
uniform float opacity;
in vec2 uv;
out vec4 result;
void main() { result=texture(image,uv)*opacity; }'''
_FULL_VERTEX = '''#version 330
out vec2 uv;
void main() {
    vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);
    uv=p;
    gl_Position=vec4(p*2.0-1.0,0,1);
}'''
_RESIZE = '''#version 330
uniform sampler2D image;
uniform ivec2 output_size;
uniform int axis;
uniform bool flip_y;
out vec4 result;
float lanczos(float x) {
    x=abs(x);
    if(x<0.00001) return 1.0;
    if(x>=3.0) return 0.0;
    float a=3.141592653589793*x;
    return sin(a)*sin(a/3.0)/(a*a/3.0);
}
void main() {
    ivec2 dims=textureSize(image,0);
    vec2 output_pos=gl_FragCoord.xy;
    if(flip_y) output_pos.y=float(output_size.y)-output_pos.y;
    vec2 source_pos=output_pos*vec2(dims)/vec2(output_size)-0.5;
    float scale=max(1.0,float(dims[axis])/float(output_size[axis]));
    int first=max(0,int(ceil(source_pos[axis]-3.0*scale)));
    int last=min(dims[axis]-1,int(floor(source_pos[axis]+3.0*scale)));
    vec4 sum=vec4(0);
    float weight=0.0;
    for(int k=first;k<=last;k++) {
        float w=lanczos((float(k)-source_pos[axis])/scale);
        ivec2 p=ivec2(floor(source_pos+0.5));
        p[axis]=k;
        p=clamp(p,ivec2(0),dims-1);
        sum+=texelFetch(image,p,0)*w;
        weight+=w;
    }
    result=clamp(sum/max(weight,0.00001),0.0,1.0);
}'''
_GRADIENT = '''#version 330
uniform vec3 edge;
uniform vec3 center;
uniform vec2 focus;
in vec2 uv;
out vec4 result;
void main() {
    vec2 p=vec2(uv.x,1.0-uv.y);
    vec2 delta=(p-focus)/vec2(0.61,0.71);
    float w=exp(-2.35*dot(delta,delta));
    result=vec4(mix(edge,center,w),1);
}'''
_TRANSITION = '''#version 330
uniform sampler2D previous;
uniform sampler2D current;
uniform float amount;
uniform int kind;
uniform vec4 dip_color;
in vec2 uv;
out vec4 result;
void main() {
    vec4 a=texture(previous,uv),b=texture(current,uv);
    if(kind==0) result=mix(a,b,amount);
    else if(kind==1) result=amount<0.5 ? mix(a,dip_color,amount*2.0) : mix(dip_color,b,amount*2.0-1.0);
    else if(uv.x<1.0-amount) result=texture(previous,uv+vec2(amount,0));
    else result=texture(current,uv-vec2(1.0-amount,0));
}'''


@lru_cache(maxsize=512)
def _triangulate(points):
    """Ear clipping for a simple polygon, including concave silhouettes."""
    points=list(points)
    if len(points)>1 and points[0]==points[-1]: points.pop()
    points=[p for i,p in enumerate(points) if i==0 or p!=points[i-1]]
    if len(points)<3: return ()
    def cross(a,b,c): return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    area=sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(points,points[1:]+points[:1]))
    if area<0: points.reverse()
    remaining=list(range(len(points)))
    result=[]
    while len(remaining)>3:
        found=False
        for i,b in enumerate(remaining):
            a,c=remaining[i-1],remaining[(i+1)%len(remaining)]
            pa,pb,pc=points[a],points[b],points[c]
            if cross(pa,pb,pc)<=1e-9: continue
            if any(cross(pa,pb,points[k])>1e-9 and cross(pb,pc,points[k])>1e-9
                   and cross(pc,pa,points[k])>1e-9 for k in remaining if k not in (a,b,c)):
                continue
            result.extend((pa,pb,pc))
            remaining.pop(i)
            found=True
            break
        if not found:
            # Collinear samples can occur in cubic paths; remove only zero-area corners.
            for i,b in enumerate(remaining):
                if abs(cross(points[remaining[i-1]],points[b],points[remaining[(i+1)%len(remaining)]]))<1e-8:
                    remaining.pop(i)
                    found=True
                    break
            if not found: raise ValueError('GPU polygon must be simple (no self intersections)')
    if len(remaining)==3: result.extend(points[k] for k in remaining)
    return tuple(result)


class GPUDevice:
    """One thread-bound GL context and a bounded texture cache per render."""
    def __init__(self,*,texture_budget=64*1024*1024):
        try:
            import moderngl
        except ImportError as error:
            raise GPUUnavailable('Install GPU support: pip install "motionkit2d[gpu]"') from error
        self.gl=moderngl
        try:
            self.ctx=moderngl.create_standalone_context(require=330)
        except Exception as error:
            if sys.platform.startswith('linux'):
                try: self.ctx=moderngl.create_standalone_context(require=330,backend='egl')
                except Exception as fallback: raise GPUUnavailable(str(fallback)) from error
            else: raise GPUUnavailable(str(error)) from error
        renderer=self.ctx.info.get('GL_RENDERER','unknown')
        if any(name in renderer.lower() for name in ('llvmpipe','softpipe','software rasterizer','gdi generic')):
            self.ctx.release()
            raise GPUUnavailable(f'Software OpenGL is not a GPU: {renderer}')
        self.info={'vendor':self.ctx.info.get('GL_VENDOR'),'renderer':renderer,
                   'version':self.ctx.info.get('GL_VERSION')}
        self.surfaces=[]
        self.textures=OrderedDict()
        self.texture_bytes=0
        self.texture_budget=texture_budget
        self.programs={}
        self.vaos={}
        try:
            self.buffer=self.ctx.buffer(reserve=1024*1024,dynamic=True)
            for name,vertex,fragment,fmt,attrs in (
                ('solid',_VERTEX,_SOLID,'2f 4f',('position','color')),
                ('sprite',_QUAD_VERTEX,_SPRITE,'2f 2f',('position','texcoord')),
                ('resize',_FULL_VERTEX,_RESIZE,None,()),
                ('gradient',_FULL_VERTEX,_GRADIENT,None,()),
                ('transition',_FULL_VERTEX,_TRANSITION,None,())):
                p=self.ctx.program(vertex_shader=vertex,fragment_shader=fragment)
                self.programs[name]=p
                self.vaos[name]=self.ctx.vertex_array(p,[(self.buffer,fmt,*attrs)] if fmt else [])
            for name in ('sprite','resize'): self.programs[name]['image']=0
            self.programs['transition']['previous']=0
            self.programs['transition']['current']=1
        except Exception as error:
            self.close()
            raise GPUUnavailable(f'GPU shader initialization failed: {error}') from error

    def canvas(self,width,height,*,scale=draw.S):
        return GPUCanvas(self,width,height,scale=scale)

    def _bind(self,canvas,*,blend=True):
        canvas.fbo.use()
        self.ctx.viewport=(0,0,*canvas.size)
        if blend:
            self.ctx.enable(self.gl.BLEND)
            self.ctx.blend_func=(self.gl.ONE,self.gl.ONE_MINUS_SRC_ALPHA)
        else: self.ctx.disable(self.gl.BLEND)

    def _vertices(self,canvas,name,vertices):
        self._bind(canvas)
        data=np.asarray(vertices,dtype='f4').tobytes()
        if len(data)>self.buffer.size: self.buffer.orphan(len(data)*2)
        self.buffer.write(data)
        self.programs[name]['extent']=(canvas.width,canvas.height)
        self.vaos[name].render(self.gl.TRIANGLES,vertices=len(vertices))

    def texture(self,image,key=None):
        # Mutable Pillow images always upload again; only explicit immutable keys cache.
        immutable=key is not None
        if not immutable: key=('stream',image.size,image.mode)
        if key in self.textures:
            texture,nbytes=self.textures.pop(key)
            self.textures[key]=(texture,nbytes)
            if not immutable:
                source=image.convert('RGBa') if image.mode=='RGBA' else image.convert('RGB')
                texture.write(source.tobytes(),alignment=1)
            return texture
        source=image.convert('RGBa') if image.mode=='RGBA' else image.convert('RGB')
        texture=self.ctx.texture(source.size,len(source.getbands()),source.tobytes(),alignment=1)
        texture.filter=(self.gl.LINEAR,self.gl.LINEAR)
        texture.repeat_x=texture.repeat_y=False
        nbytes=source.width*source.height*len(source.getbands())
        self.textures[key]=(texture,nbytes)
        self.texture_bytes+=nbytes
        while self.texture_bytes>self.texture_budget and len(self.textures)>1:
            _,(old,size)=self.textures.popitem(last=False)
            self.texture_bytes-=size
            old.release()
        return texture

    def downsample(self,source,intermediate,output,*,flip_y=True):
        source.flush()
        for src,dst,axis,flip in ((source,intermediate,0,False),(intermediate,output,1,flip_y)):
            self._bind(dst,blend=False)
            src.texture.use(0)
            p=self.programs['resize']
            p['output_size']=dst.size
            p['axis']=axis
            p['flip_y']=flip
            self.vaos['resize'].render(self.gl.TRIANGLES,vertices=3)
        return output.fbo.read(components=3,alignment=1)

    def close(self):
        for surface in list(self.surfaces): surface.release()
        for texture,_ in self.textures.values(): texture.release()
        self.textures.clear()
        for vao in self.vaos.values(): vao.release()
        for p in self.programs.values(): p.release()
        if hasattr(self,'buffer'): self.buffer.release()
        self.ctx.release()

    def __enter__(self): return self
    def __exit__(self,*args): self.close()


class GPUCanvas:
    """Design-pixel canvas usable with supported draw/effects primitives.

    Use Scene(..., gpu_paint=paint_gpu) to opt into this canvas. Arbitrary Pillow
    methods are intentionally not emulated. A layer can be used as a context manager.
    """
    _motionkit_gpu=True
    mode='RGBA'

    def __init__(self,device,width,height,*,scale=draw.S):
        self.device=device
        self.width,self.height=width,height
        self.size=(round(width*scale),round(height*scale))
        if min(self.size)<1: raise ValueError('GPU canvas dimensions must be positive')
        self.texture=device.ctx.texture(self.size,4)
        self.texture.filter=(device.gl.LINEAR,device.gl.LINEAR)
        self.texture.repeat_x=self.texture.repeat_y=False
        self.fbo=device.ctx.framebuffer([self.texture])
        self.pending=[]
        self.released=False
        device.surfaces.append(self)
        self.clear((0,0,0,0))

    def clear(self,color='#000000'):
        self.pending.clear()
        r,g,b,a=_color(color)
        self.fbo.clear(r*a,g*a,b*a,a)

    def flush(self):
        if self.pending:
            self.device._vertices(self,'solid',self.pending)
            self.pending.clear()

    def _mesh(self,points,color):
        if color is None: return
        c=_color(color)
        if c[3]<=0: return
        self.pending.extend((*p,*c) for p in points)
        if len(self.pending)>=16384: self.flush()

    def polygon(self,points,color):
        self._mesh(_triangulate(tuple(tuple(p) for p in points)),color)

    def oval(self,x,y,rx,ry,color,outline=None,width=1):
        if rx<=0 or ry<=0: return
        steps=max(24,min(128,math.ceil(max(rx,ry)*1.5)))
        rim=[(x+rx*math.cos(i*math.tau/steps),y+ry*math.sin(i*math.tau/steps)) for i in range(steps)]
        if color is not None:
            self._mesh([p for a,b in zip(rim,rim[1:]+rim[:1]) for p in ((x,y),a,b)],color)
        if outline is not None: self.line(rim+[rim[0]],outline,width)

    def rect(self,x,y,w,h,r,color,outline=None,width=1):
        if w<=0 or h<=0: return
        r=min(max(0,r),w/2,h/2)
        points=[]
        for cx,cy,start in ((x+w-r,y+r,-math.pi/2),(x+w-r,y+h-r,0),
                            (x+r,y+h-r,math.pi/2),(x+r,y+r,math.pi)):
            points.extend((cx+r*math.cos(start+i*math.pi/16),cy+r*math.sin(start+i*math.pi/16)) for i in range(9))
        if color is not None:
            self._mesh([p for a,b in zip(points,points[1:]+points[:1]) for p in ((x+w/2,y+h/2),a,b)],color)
        if outline is not None: self.line(points+[points[0]],outline,width)

    def line(self,points,color,width=1,round_ends=False):
        points=list(points)
        points=[p for i,p in enumerate(points) if i==0 or p!=points[i-1]]
        if len(points)<2 or width<=0: return
        normals=[]
        for a,b in zip(points,points[1:]):
            dx,dy=b[0]-a[0],b[1]-a[1]
            length=math.hypot(dx,dy)
            normals.append((-dy/length,dx/length))
        closed=len(points)>3 and points[0]==points[-1]
        edges=[]
        for i,(x,y) in enumerate(points):
            previous=normals[i-1] if i else normals[-1] if closed else normals[0]
            following=normals[i] if i<len(normals) else normals[0] if closed else normals[-1]
            nx,ny=previous[0]+following[0],previous[1]+following[1]
            length=math.hypot(nx,ny)
            if length<1e-8: nx,ny=following
            else: nx,ny=nx/length,ny/length
            distance=min(width*2,width/2/max(.25,nx*following[0]+ny*following[1]))
            edges.append(((x+nx*distance,y+ny*distance),(x-nx*distance,y-ny*distance)))
        mesh=[]
        for (p,q),(r,s) in zip(edges,edges[1:]):
            mesh.extend((p,q,r,q,s,r))
        self._mesh(mesh,color)
        if round_ends and not closed:
            for x,y in (points[0],points[-1]): self.oval(x,y,width/2,width/2,color)

    def sprite(self,image,x,y,*,scale=1,rotation=0,opacity=1,anchor=(.5,.5),cache_key=None):
        if scale<=0 or opacity<=0: return
        if image is self: raise ValueError('A GPU canvas cannot sample itself; use a separate layer')
        self.flush()
        native=getattr(image,'_motionkit_gpu',False)
        if native:
            if image.device is not self.device: raise ValueError('GPU layers must share a device')
            image.flush()
            texture=image.texture
            w,h=image.width*scale,image.height*scale
        else:
            texture=self.device.texture(image,cache_key)
            w,h=image.width/draw.S*scale,image.height/draw.S*scale
        angle=math.radians(rotation)
        def vertex(u,v):
            dx,dy=(u-anchor[0])*w,(v-anchor[1])*h
            return (x+dx*math.cos(angle)+dy*math.sin(angle),
                    y-dx*math.sin(angle)+dy*math.cos(angle),u,1-v if native else v)
        vertices=[vertex(u,v) for u,v in ((0,0),(0,1),(1,0),(1,0),(0,1),(1,1))]
        texture.use(0)
        self.device.programs['sprite']['opacity']=draw.clamp(opacity)
        self.device._vertices(self,'sprite',vertices)

    def paste(self,image,box=None,amount=1):
        """Color fills use physical pixel boxes, matching Pillow's paste contract."""
        if isinstance(image,(str,tuple)):
            if box is None: return self.clear(image)
            x0,y0,x1,y1=box
            factor=self.size[0]/self.width
            self.rect(x0/factor,y0/factor,(x1-x0)/factor,(y1-y0)/factor,0,image)
        else:
            x,y=box or (0,0)
            self.sprite(image,x/draw.S,y/draw.S,anchor=(0,0),opacity=amount)

    def text(self,x,y,value,size=36,*,c=draw.WHITE,style='regular',align='center',
             amount=1,glow=False,tracking=0,focus=1):
        if amount<=.003: return
        from unicodedata import normalize
        parts=((value,c),) if isinstance(value,str) else tuple(value)
        parts=tuple((normalize('NFC',run),color) for run,color in parts)
        tile,w,pad,ascent=draw.text_asset(parts,size,style,tracking,glow)
        key=('text',parts,size,style,tracking,glow)
        if focus<.985:
            # Transitional focus blur remains CPU; the settled glyph texture caches.
            from PIL import ImageFilter
            tile=tile.convert('RGBa').filter(ImageFilter.GaussianBlur(8*(1-focus)*draw.S)).convert('RGBA')
            key=None
        xx=x-pad/draw.S-(w/2/draw.S if align=='center' else w/draw.S if align=='right' else 0)
        yy=y-pad/draw.S-ascent/draw.S+size*.33
        self.sprite(tile,xx,yy,anchor=(0,0),opacity=amount,cache_key=key)

    def gradient(self,edge,center,focus=(.5,.5)):
        self.flush()
        self.device._bind(self,blend=False)
        p=self.device.programs['gradient']
        p['edge']=_color(edge)[:3]; p['center']=_color(center)[:3]; p['focus']=focus
        self.device.vaos['gradient'].render(self.device.gl.TRIANGLES,vertices=3)

    def wash(self,color,opacity):
        r,g,b,a=_color(color)
        self.rect(0,0,self.width,self.height,0,(round(r*255),round(g*255),round(b*255),round(a*255*draw.clamp(opacity))))

    def layer(self,width=None,height=None):
        return self.device.canvas(width or self.width,height or self.height)

    def release(self):
        if self.released: return
        self.pending.clear()
        self.fbo.release(); self.texture.release()
        self.released=True
        self.device.surfaces.remove(self)

    def __enter__(self): return self
    def __exit__(self,*args): self.release()


class GPUFrames:
    """Render native or legacy scenes, transitions and Lanczos downsample."""
    def __init__(self,video):
        self.video=video
        self.device=GPUDevice()
        self.native_scene_paints=0
        self.raster_scene_uploads=0
        try:
            w,h=video.width,video.height
            self.current=self.device.canvas(w,h)
            self.previous=self.device.canvas(w,h)
            self.combined=self.device.canvas(w,h)
            self.intermediate=self.device.canvas(w,h*draw.S,scale=1)
            self.output=self.device.canvas(w,h,scale=1)
        except Exception as error:
            self.device.close()
            raise GPUUnavailable(f'GPU render-target allocation failed: {error}') from error

    def _paint(self,slot,offset,canvas):
        v=self.video
        scene=v.scenes[slot]
        canvas.clear(v.background)
        if scene.gpu_paint is not None:
            f=Frame(v.starts[slot]+offset,offset,v.lengths[slot],v.fps,v.width,v.height)
            scene.gpu_paint(canvas,f)
            self.native_scene_paints+=1
        elif hasattr(scene.paint,'supports_gpu'):
            f=Frame(v.starts[slot]+offset,offset,v.lengths[slot],v.fps,v.width,v.height)
            if scene.paint.supports_gpu(f):
                scene.paint.paint_gpu(canvas,f)
                self.native_scene_paints+=1
            else:
                canvas.sprite(v._paint(slot,offset),0,0,anchor=(0,0))
                self.raster_scene_uploads+=1
        else:
            canvas.sprite(v._paint(slot,offset),0,0,anchor=(0,0))
            self.raster_scene_uploads+=1
        canvas.flush()

    def _read(self,canvas):
        return self.device.downsample(canvas,self.intermediate,self.output)

    def from_image(self,image):
        self.current.clear(self.video.background)
        self.current.sprite(image,0,0,anchor=(0,0))
        self.raster_scene_uploads+=1
        return self._read(self.current)

    def frame(self,index):
        from bisect import bisect_right
        from .effects import curve
        v=self.video
        slot=bisect_right(v.starts,index)-1
        offset=index-v.starts[slot]
        transition=v.scenes[slot].transition
        if transition and offset<v.transitions[slot] and (transition.kind not in {'crossfade','dip','slide'} or transition.ease in {'back','bounce','elastic','spring'}):
            # Read both source frames from the selected backend, then composite.
            self._paint(slot,offset,self.current)
            current=Image.frombytes('RGB',(v.width,v.height),self._read(self.current))
            previous_offset=(v.lengths[slot-1]-v.transitions[slot]+offset
                             if transition.mode=='overlap' else v.lengths[slot-1]-1)
            self._paint(slot-1,previous_offset,self.previous)
            previous=Image.frombytes('RGB',(v.width,v.height),self._read(self.previous))
            return transition.combine(previous,current,offset/(v.transitions[slot]-1)).tobytes()
        self._paint(slot,offset,self.current)
        overlap=v.transitions[slot]
        if offset>=overlap: return self._read(self.current)
        tr=v.scenes[slot].transition
        previous_offset=v.lengths[slot-1]-overlap+offset if tr.mode=='overlap' else v.lengths[slot-1]-1
        self._paint(slot-1,previous_offset,self.previous)
        self.device._bind(self.combined,blend=False)
        self.previous.texture.use(0); self.current.texture.use(1)
        p=self.device.programs['transition']
        p['amount']=curve(offset/(overlap-1),tr.ease)
        p['kind']=('crossfade','dip','slide').index(tr.kind)
        p['dip_color']=_color(tr.color)
        self.device.vaos['transition'].render(self.device.gl.TRIANGLES,vertices=3)
        return self._read(self.combined)

    def close(self): self.device.close()
    def __enter__(self): return self
    def __exit__(self,*args): self.close()


def gpu_info():
    """Probe a real hardware GL context; no import-time initialization."""
    try:
        with GPUDevice() as device: return {'available':True,**device.info}
    except GPUUnavailable as error:
        return {'available':False,'reason':str(error)}
