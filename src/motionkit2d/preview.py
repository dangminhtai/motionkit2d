"""Loopback browser preview with an isolated project rendering worker."""
from concurrent.futures import ProcessPoolExecutor
from bisect import bisect_right
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer as _ThreadingHTTPServer
from io import BytesIO
import json
from pathlib import Path
import runpy
from socketserver import TCPServer
import sys
from threading import BoundedSemaphore
from time import perf_counter
from urllib.parse import parse_qs, urlsplit

from .timeline import Video

_VIDEO=None
_SIGNATURE=None
_ERROR=None
_CACHE={}
_ASSETS=()
_MODULES={}
_CACHE_LIMIT=64*1024*1024


class ThreadingHTTPServer(_ThreadingHTTPServer):
    """Bind loopback without a reverse-DNS lookup during server startup."""
    def server_bind(self):
        TCPServer.server_bind(self)
        self.server_name='localhost'
        self.server_port=self.server_address[1]


def _render(project,index,backend,force=False,overlay=False):
    global _VIDEO,_SIGNATURE,_ERROR,_CACHE,_ASSETS,_MODULES
    path=Path(project).resolve()
    def signature():
        result=[]
        for item in (path,*_ASSETS):
            try:
                stat=item.stat(); result.append((str(item),stat.st_mtime_ns,stat.st_size))
            except FileNotFoundError: result.append((str(item),None,None))
        return tuple(result)
    current=signature()
    if force or current!=_SIGNATURE:
        try:
            if path.suffix.lower()=='.json':
                from .compiler import load_manifest
                candidate=load_manifest(path)
                assets=()
            else:
                for name in _MODULES:
                    previous=sys.modules.pop(name,None)
                    cached=getattr(previous,'__cached__',None)
                    if cached: Path(cached).unlink(missing_ok=True)
                before=set(sys.modules)
                sys.path.insert(0,str(path.parent))
                try: result=runpy.run_path(str(path))
                finally: sys.path.pop(0)
                candidate=result.get('VIDEO')
                modules={}
                for name in set(sys.modules)-before:
                    source=getattr(sys.modules[name],'__file__',None)
                    if source:
                        source=Path(source).resolve()
                        if source.is_relative_to(path.parent): modules[name]=source
                assets=tuple((path.parent/entry).resolve() for entry in result.get('PREVIEW_ASSETS',()))+tuple(modules.values())
            if not isinstance(candidate,Video):
                raise ValueError('Project must expose VIDEO = Video(...)')
            _VIDEO=candidate
            _ASSETS=assets
            if path.suffix.lower()!='.json': _MODULES=modules
            _CACHE.clear()
            _ERROR=None
        except Exception as error:
            _ERROR=f'{type(error).__name__}: {error}'
        _SIGNATURE=signature()
    if _VIDEO is None:
        return {'error':_ERROR or 'Project has not loaded'},None
    metadata={'frames':_VIDEO.frame_count,'fps':_VIDEO.fps,'width':_VIDEO.width,
              'height':_VIDEO.height,'backend':backend,'error':_ERROR,
              'scenes':[{'name':scene.name,'start':start,'end':start+length-1}
                        for scene,start,length in zip(_VIDEO.scenes,_VIDEO.starts,_VIDEO.lengths)]}
    if index is None: return metadata,None
    if not 0<=index<_VIDEO.frame_count:
        return {**metadata,'error':'Frame index out of range'},None
    key=(id(_VIDEO),index,backend,overlay)
    if key not in _CACHE:
        started=perf_counter()
        try:
            image=_VIDEO.frame(index,backend=backend)
            if overlay:
                from PIL import ImageDraw
                from .rig import sample, Transform
                from .scene_graph import SceneGraph
                slot=bisect_right(_VIDEO.starts,index)-1
                graph=_VIDEO.scenes[slot].paint
                if isinstance(graph,SceneGraph):
                    t=(index-_VIDEO.starts[slot])/_VIDEO.fps
                    camera=sample(graph.camera,t)
                    view=camera.transform(_VIDEO.width,_VIDEO.height) if camera else Transform()
                    pen=ImageDraw.Draw(image)
                    from .rig import Character, Prop, Attachment
                    from .interactions import Choreography
                    for node in graph.nodes.values():
                        bounds=graph.world_bounds(node.id,t)
                        if bounds is None: continue
                        root=node
                        while root.parent: root=graph.nodes[root.parent]
                        tr=Transform() if root.screen_space else view
                        points=[tr.point(bounds.anchor(u,v)) for u,v in ((0,0),(1,0),(1,1),(0,1))]
                        pen.line(points+[points[0]],fill='#FF405D',width=1)
                        x,y=tr.point(bounds.anchor(.5,.5))
                        pen.ellipse((x-2,y-2,x+2,y+2),outline='#65E595')
                        content=node.content
                        if isinstance(content,Character):
                            names=tuple(sample(content.pose,t).joints)
                        else:
                            prop=(content.child if isinstance(content,Attachment) else
                                  content.prop if isinstance(content,Choreography) else content)
                            names=tuple(prop.asset.anchors) if isinstance(prop,Prop) else ()
                        if names:
                            bound=graph.bind(node.id)
                            for name in names:
                                x,y=tr.point(bound.anchor(name,t))
                                pen.ellipse((x-2,y-2,x+2,y+2),fill='#65E595')
            stream=BytesIO(); image.save(stream,format='PNG')
            payload=stream.getvalue()
            metadata['render_ms']=round((perf_counter()-started)*1000,3)
            metadata['cache_hit']=False
            if len(payload)>_CACHE_LIMIT: return metadata,payload
            _CACHE[key]=payload
            while sum(map(len,_CACHE.values()))>_CACHE_LIMIT:
                _CACHE.pop(next(iter(_CACHE)))
        except Exception as error:
            return {**metadata,'error':f'{type(error).__name__}: {error}'},None
    else:
        metadata['render_ms']=0
        metadata['cache_hit']=True
    return metadata,_CACHE[key]


_HTML=b'''<!doctype html><html lang="en"><meta charset="utf-8"><title>MotionKit2D Preview</title>
<style>body{font:15px system-ui;background:#171b20;color:#eee;max-width:1000px;margin:24px auto}
img{width:100%;background:#111}button,input{margin:8px}#error{color:#ff9c9c;white-space:pre-wrap}</style>
<h1>MotionKit2D Preview</h1><p id="info"></p><img id="frame" alt="Preview frame">
<div><button id="play">Play</button><button id="prev">-1</button><button id="next">+1</button>
<button id="reload">Reload</button><label><input id="overlay" type="checkbox">Bounds + anchors</label>
<label>Scene <select id="scene"></select></label>
<input id="seek" type="range" min="0" value="0"><span id="number"></span></div>
<pre id="error"></pre><script>
let n=0,meta=null,timer=null,request=0,renderInfo='';
async function update(force=false){let serial=++request;
 const r=await fetch('/frame?index='+n+(force?'&reload=1':'')+(document.querySelector('#overlay').checked?'&overlay=1':''));
 if(serial!==request)return;
 if(r.status===429){setTimeout(()=>{if(serial===request)update()},50);return}
 if(!r.ok){document.querySelector('#error').textContent=await r.text();return}
 renderInfo=r.headers.get('X-Preview-Cache')==='yes'?'cached':
   ('render '+r.headers.get('X-Render-Ms')+' ms');
 const url=URL.createObjectURL(await r.blob());let img=document.querySelector('#frame');
 img.onload=()=>URL.revokeObjectURL(url);img.src=url;
 await status();document.querySelector('#seek').value=n;document.querySelector('#number').textContent=n;}
async function status(){meta=await(await fetch('/metadata')).json();
 document.querySelector('#seek').max=Math.max(0,meta.frames-1);
 const select=document.querySelector('#scene');
 if(select.options.length!==meta.scenes.length){select.replaceChildren(...meta.scenes.map((scene,i)=>
   new Option(scene.name,i)))}
 let selected=0;meta.scenes.forEach((scene,i)=>{if(scene.start<=n)selected=i});
 select.value=String(selected);
 document.querySelector('#info').textContent=meta.width+'x'+meta.height+' / timeline '+meta.fps+' fps / '+meta.backend+' / '+renderInfo;
 document.querySelector('#error').textContent=meta.error||'';}
document.querySelector('#seek').oninput=e=>{n=+e.target.value;update()};
document.querySelector('#prev').onclick=()=>{n=Math.max(0,n-1);update()};
document.querySelector('#next').onclick=()=>{n=Math.min(meta.frames-1,n+1);update()};
document.querySelector('#reload').onclick=()=>update(true);
document.querySelector('#overlay').onchange=()=>update();
document.querySelector('#scene').onchange=e=>{n=meta.scenes[+e.target.value].start;update()};
document.querySelector('#play').onclick=e=>{if(timer){clearInterval(timer);timer=null;e.target.textContent='Play'}
 else{timer=setInterval(()=>{n=(n+1)%meta.frames;update()},1000/meta.fps);e.target.textContent='Pause'}};
status().then(()=>update());</script></html>'''


def serve_preview(project,*,backend='cpu',port=0):
    """Block while serving a local preview; close worker and server on exit."""
    project=Path(project).resolve()
    if backend not in {'cpu','gpu'}: raise ValueError('Preview backend must be cpu or gpu')
    if not project.is_file(): raise FileNotFoundError(project)
    with ProcessPoolExecutor(max_workers=1) as pool:
        slots=BoundedSemaphore(2)
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                url=urlsplit(self.path)
                frame=None
                if url.path=='/':
                    body=_HTML; kind='text/html; charset=utf-8'; code=200
                elif url.path in {'/metadata','/frame'}:
                    if not slots.acquire(blocking=False):
                        body=b'Render worker is busy';kind='text/plain';code=429
                    else:
                        try:
                            query=parse_qs(url.query)
                            try: index=int(query['index'][0]) if url.path=='/frame' else None
                            except (KeyError,ValueError): index=-1
                            metadata,frame=pool.submit(_render,str(project),index,backend,
                                                       'reload' in query,'overlay' in query).result()
                            if url.path=='/frame' and frame is not None:
                                body=frame;kind='image/png';code=200
                            else:
                                body=json.dumps(metadata).encode();kind='application/json';code=200 if url.path=='/metadata' else 422
                        finally: slots.release()
                else:
                    body=b'Not found';kind='text/plain';code=404
                self.send_response(code);self.send_header('Content-Type',kind)
                if url.path=='/frame' and frame is not None:
                    self.send_header('X-Render-Ms',str(metadata['render_ms']))
                    self.send_header('X-Preview-Cache','yes' if metadata['cache_hit'] else 'no')
                self.send_header('Content-Length',str(len(body)))
                self.send_header('Cache-Control','no-store')
                self.end_headers();self.wfile.write(body)

            def log_message(self,*args): pass

        with ThreadingHTTPServer(('127.0.0.1',port),Handler) as server:
            print(f'Preview: http://127.0.0.1:{server.server_port}/',flush=True)
            server.serve_forever()
