"""Preview reload and recovery against a real project file."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler
import os
import sys
import tempfile
import threading
import traceback
import unittest
import urllib.request
from unittest.mock import patch

from motionkit2d.preview import _render, serve_preview, ThreadingHTTPServer


class PreviewTests(unittest.TestCase):
    def await_server(self,ready,thread,failures):
        if not ready.wait(10):
            frame=sys._current_frames().get(thread.ident)
            stack=''.join(traceback.format_stack(frame)) if frame else '<thread exited>'
            self.fail(f'Preview server failed: {failures}\n{stack}')
        self.assertEqual(failures,[])

    def test_loopback_bind_does_not_wait_for_reverse_dns(self):
        with patch('socket.getfqdn',side_effect=AssertionError('reverse DNS')):
            with ThreadingHTTPServer(('127.0.0.1',0),BaseHTTPRequestHandler) as server:
                self.assertEqual(server.server_name,'localhost')
                self.assertGreater(server.server_port,0)

    def test_busy_preview_returns_429_without_handler_error(self):
        with tempfile.TemporaryDirectory() as directory:
            project=Path(directory)/'busy_project.py'
            project.write_text('from motionkit2d import Video,Scene\n'
                               "VIDEO=Video([Scene('x',1,lambda im,f:None)],"
                               'width=8,height=8,fps=1)\n',encoding='utf-8')
            ready=threading.Event();holder={};failures=[]
            def capture(*args,**kwargs):
                server=ThreadingHTTPServer(*args,**kwargs)
                holder['server']=server;ready.set()
                return server
            def serve():
                try: serve_preview(project)
                except Exception as error: failures.append(repr(error));ready.set()
            with patch('motionkit2d.preview.ProcessPoolExecutor',ThreadPoolExecutor), \
                 patch('motionkit2d.preview.ThreadingHTTPServer',side_effect=capture), \
                 patch('motionkit2d.preview.BoundedSemaphore') as semaphore:
                semaphore.return_value.acquire.return_value=False
                thread=threading.Thread(target=serve,daemon=True)
                thread.start();self.await_server(ready,thread,failures)
                server=holder['server']
                try:
                    with self.assertRaises(urllib.error.HTTPError) as error:
                        urllib.request.urlopen(f'http://127.0.0.1:{server.server_port}/frame?index=0',timeout=10)
                    self.assertEqual(error.exception.code,429)
                finally:
                    server.shutdown();thread.join(10)
                self.assertFalse(thread.is_alive())

    def test_loopback_http_preview_serves_metadata_frame_and_ui(self):
        with tempfile.TemporaryDirectory() as directory:
            project=Path(directory)/'http_project.py'
            project.write_text('from motionkit2d import Video,Scene\n'
                               "VIDEO=Video([Scene('x',1,lambda im,f:im.paste('red',(0,0,*im.size)))],"
                               'width=32,height=32,fps=1)\n',encoding='utf-8')
            ready=threading.Event();holder={};failures=[]
            def capture(*args,**kwargs):
                server=ThreadingHTTPServer(*args,**kwargs)
                holder['server']=server;ready.set()
                return server
            def serve():
                try: serve_preview(project,backend='cpu')
                except Exception as error: failures.append(error)
            with patch('motionkit2d.preview.ProcessPoolExecutor',ThreadPoolExecutor), \
                 patch('motionkit2d.preview.ThreadingHTTPServer',side_effect=capture):
                thread=threading.Thread(target=serve,daemon=True)
                thread.start()
                self.await_server(ready,thread,failures)
                server=holder['server']
                try:
                    base=f'http://127.0.0.1:{server.server_port}'
                    with urllib.request.urlopen(base+'/metadata',timeout=10) as response:
                        data=response.read()
                        self.assertIn(b'"frames": 1',data)
                        self.assertIn(b'"scenes":',data)
                    with urllib.request.urlopen(base+'/frame?index=0',timeout=10) as response:
                        self.assertIsNotNone(response.headers.get('X-Render-Ms'))
                        self.assertTrue(response.read().startswith(b'\x89PNG\r\n\x1a\n'))
                    with urllib.request.urlopen(base+'/',timeout=10) as response:
                        self.assertIn(b'Bounds + anchors',response.read())
                finally:
                    server.shutdown();thread.join(10)
                self.assertFalse(thread.is_alive())
                self.assertEqual(failures,[])

    def test_anchor_overlay_marks_prop_anchor(self):
        from io import BytesIO
        from PIL import Image
        with tempfile.TemporaryDirectory() as directory:
            project=Path(directory)/'anchors.py'
            project.write_text('from motionkit2d import Asset,Prop,Transform,Video,Scene,SceneGraph,Node\n'
                               "asset=Asset('dot',(10,10),{'grip':(5,5)},lambda image:None)\n"
                               "VIDEO=Video([Scene('x',1,SceneGraph([Node('prop',Prop(asset,transform=Transform(10,10)))]))],"
                               'width=32,height=32,fps=1)\n',encoding='utf-8')
            _,plain=_render(str(project),0,'cpu',True)
            _,marked=_render(str(project),0,'cpu',False,True)
            self.assertNotEqual(Image.open(BytesIO(plain)).getpixel((15,15)),
                                Image.open(BytesIO(marked)).getpixel((15,15)))

    def test_imported_project_module_reloads_after_edit(self):
        with tempfile.TemporaryDirectory() as directory:
            project=Path(directory)/'project.py'
            helper=Path(directory)/'preview_helper_colors.py'
            project.write_text('from motionkit2d import Video, Scene\n'
                               'from preview_helper_colors import COLOR\n'
                               "VIDEO=Video([Scene('x',1,lambda im,f:im.paste(COLOR,(0,0,*im.size)))],"
                               'width=32,height=32,fps=1)\n',encoding='utf-8')
            helper.write_text("COLOR='red'\n",encoding='utf-8')
            second=helper.stat().st_mtime_ns//1_000_000_000
            os.utime(helper,ns=(second*1_000_000_000+100_000_000,)*2)
            with patch.object(sys,'dont_write_bytecode',False):
                _,first=_render(str(project),0,'cpu',True)
                self.assertTrue(list((Path(directory)/'__pycache__').glob('preview_helper_colors*.pyc')))
                helper.write_text("COLOR='tan'\n",encoding='utf-8')
                os.utime(helper,ns=(second*1_000_000_000+200_000_000,)*2)
                _,updated=_render(str(project),0,'cpu')
            self.assertNotEqual(first,updated)

    def test_declared_asset_change_invalidates_cached_frame(self):
        with tempfile.TemporaryDirectory() as directory:
            project=Path(directory)/'asset_project.py'
            asset=Path(directory)/'color.txt';asset.write_text('red',encoding='utf-8')
            project.write_text('from pathlib import Path\nfrom motionkit2d import Video,Scene\n'
                               "PREVIEW_ASSETS=['color.txt']\n"
                               "color=Path(__file__).with_name('color.txt').read_text().strip()\n"
                               "VIDEO=Video([Scene('x',1,lambda im,f:im.paste(color,(0,0,*im.size)))],"
                               'width=32,height=32,fps=1)\n',encoding='utf-8')
            _,first=_render(str(project),0,'cpu',True)
            asset.write_text('blue',encoding='utf-8')
            _,updated=_render(str(project),0,'cpu')
            self.assertNotEqual(first,updated)

    def test_bounds_overlay_changes_preview_without_changing_source(self):
        with tempfile.TemporaryDirectory() as directory:
            project=Path(directory)/'graph.py'
            project.write_text('from motionkit2d import Video,Scene,SceneGraph,Node,Rect\n'
                               "VIDEO=Video([Scene('x',1,SceneGraph([Node('box',bounds=Rect(2,2,8,8))]))],"
                               'width=32,height=32,fps=1)\n',encoding='utf-8')
            _,plain=_render(str(project),0,'cpu',True)
            _,marked=_render(str(project),0,'cpu',False,True)
            _,again=_render(str(project),0,'cpu')
            self.assertNotEqual(marked,plain)
            self.assertEqual(again,plain)

    def test_reloads_and_keeps_last_good_frame_during_syntax_error(self):
        with tempfile.TemporaryDirectory() as directory:
            project=Path(directory)/'project.py'
            def write(color):
                project.write_text('from motionkit2d import Video, Scene\n'
                                   f"VIDEO=Video([Scene('x',1,lambda im,f:im.paste('{color}',(0,0,*im.size)))],"
                                   'width=32,height=32,fps=1)\n',encoding='utf-8')
            write('red')
            metadata,first=_render(str(project),0,'cpu',True)
            self.assertEqual(metadata['frames'],1)
            self.assertIsNone(metadata['error'])
            project.write_text('VIDEO = (',encoding='utf-8')
            metadata,stale=_render(str(project),0,'cpu',True)
            self.assertIn('SyntaxError',metadata['error'])
            self.assertEqual(stale,first)
            write('blue')
            metadata,updated=_render(str(project),0,'cpu',True)
            self.assertIsNone(metadata['error'])
            self.assertNotEqual(updated,first)
