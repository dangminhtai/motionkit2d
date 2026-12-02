"""Loopback browser preview with an isolated project rendering worker."""
from concurrent.futures import ProcessPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
from pathlib import Path
import runpy
import sys
from urllib.parse import parse_qs, urlsplit

from .timeline import Video

_VIDEO=None
_SIGNATURE=None
_ERROR=None
_CACHE={}


def _render(project,index,backend,force=False):
    global _VIDEO,_SIGNATURE,_ERROR,_CACHE
    path=Path(project)
    stat=path.stat()
    signature=(stat.st_mtime_ns,stat.st_size)
    if force or signature!=_SIGNATURE:
        try:
            if path.suffix.lower()=='.json':
                from .compiler import load_manifest
                candidate=load_manifest(path)
            else:
                sys.path.insert(0,str(path.parent))
                try: candidate=runpy.run_path(str(path)).get('VIDEO')
                finally: sys.path.pop(0)
            if not isinstance(candidate,Video):
                raise ValueError('Project must expose VIDEO = Video(...)')
            _VIDEO=candidate
            _CACHE.clear()
            _ERROR=None
        except Exception as error:
            _ERROR=f'{type(error).__name__}: {error}'
        _SIGNATURE=signature
    if _VIDEO is None:
        return {'error':_ERROR or 'Project has not loaded'},None
    metadata={'frames':_VIDEO.frame_count,'fps':_VIDEO.fps,'width':_VIDEO.width,
              'height':_VIDEO.height,'backend':backend,'error':_ERROR}
    if index is None: return metadata,None
    if not 0<=index<_VIDEO.frame_count:
        return {**metadata,'error':'Frame index out of range'},None
    key=(id(_VIDEO),index,backend)
    if key not in _CACHE:
        try:
            image=_VIDEO.frame(index,backend=backend)
            stream=BytesIO(); image.save(stream,format='PNG')
            _CACHE[key]=stream.getvalue()
            if len(_CACHE)>8: _CACHE.pop(next(iter(_CACHE)))
        except Exception as error:
            return {**metadata,'error':f'{type(error).__name__}: {error}'},None
    return metadata,_CACHE[key]


_HTML=b'''<!doctype html><html lang="en"><meta charset="utf-8"><title>MotionKit2D Preview</title>
<style>body{font:15px system-ui;background:#171b20;color:#eee;max-width:1000px;margin:24px auto}
img{width:100%;background:#111}button,input{margin:8px}#error{color:#ff9c9c;white-space:pre-wrap}</style>
<h1>MotionKit2D Preview</h1><p id="info"></p><img id="frame" alt="Preview frame">
<div><button id="play">Play</button><button id="prev">-1</button><button id="next">+1</button>
<button id="reload">Reload</button><input id="seek" type="range" min="0" value="0"><span id="number"></span></div>
<pre id="error"></pre><script>
let n=0,meta=null,timer=null,request=0;
async function update(force=false){let serial=++request;
 const r=await fetch('/frame?index='+n+(force?'&reload=1':''));
 if(serial!==request)return;
 if(!r.ok){document.querySelector('#error').textContent=await r.text();return}
 const url=URL.createObjectURL(await r.blob());let img=document.querySelector('#frame');
 img.onload=()=>URL.revokeObjectURL(url);img.src=url;
 await status();document.querySelector('#seek').value=n;document.querySelector('#number').textContent=n;}
async function status(){meta=await(await fetch('/metadata')).json();
 document.querySelector('#seek').max=Math.max(0,meta.frames-1);
 document.querySelector('#info').textContent=meta.width+'x'+meta.height+' / '+meta.fps+' fps / '+meta.backend;
 document.querySelector('#error').textContent=meta.error||'';}
document.querySelector('#seek').oninput=e=>{n=+e.target.value;update()};
document.querySelector('#prev').onclick=()=>{n=Math.max(0,n-1);update()};
document.querySelector('#next').onclick=()=>{n=Math.min(meta.frames-1,n+1);update()};
document.querySelector('#reload').onclick=()=>update(true);
document.querySelector('#play').onclick=e=>{if(timer){clearInterval(timer);timer=null;e.target.textContent='Play'}
 else{timer=setInterval(()=>{n=(n+1)%meta.frames;update()},1000/meta.fps);e.target.textContent='Pause'}};
status().then(()=>update());</script></html>'''


def serve_preview(project,*,backend='cpu',port=0):
    """Block while serving a local preview; close worker and server on exit."""
    project=Path(project).resolve()
    if backend not in {'cpu','gpu'}: raise ValueError('Preview backend must be cpu or gpu')
    if not project.is_file(): raise FileNotFoundError(project)
    with ProcessPoolExecutor(max_workers=1) as pool:
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                url=urlsplit(self.path)
                if url.path=='/':
                    body=_HTML; kind='text/html; charset=utf-8'; code=200
                elif url.path in {'/metadata','/frame'}:
                    query=parse_qs(url.query)
                    try: index=int(query['index'][0]) if url.path=='/frame' else None
                    except (KeyError,ValueError): index=-1
                    metadata,frame=pool.submit(_render,str(project),index,backend,'reload' in query).result()
                    if url.path=='/frame' and frame is not None:
                        body=frame;kind='image/png';code=200
                    else:
                        body=json.dumps(metadata).encode();kind='application/json';code=200 if url.path=='/metadata' else 422
                else:
                    body=b'Not found';kind='text/plain';code=404
                self.send_response(code);self.send_header('Content-Type',kind)
                self.send_header('Content-Length',str(len(body)))
                self.send_header('Cache-Control','no-store')
                self.end_headers();self.wfile.write(body)

            def log_message(self,*args): pass

        with ThreadingHTTPServer(('127.0.0.1',port),Handler) as server:
            print(f'Preview: http://127.0.0.1:{server.server_port}/',flush=True)
            server.serve_forever()
