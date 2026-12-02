"""GPU pixels/clocks, hardware output and real Windows-spawn worker ordering."""
from pathlib import Path
import shutil
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image
from motionkit2d import Scene, Transition, Video, SceneGraph, Node, Character, Transform, draw, effects, render, verify, gpu_info, register_transition
from motionkit2d.gpu import GPUFrames, GPUUnavailable


def fill(color):
    return lambda im,f:im.paste(color,(0,0,*im.size))


class GPUTests(unittest.TestCase):
    def test_integrated_scene_reports_actual_raster_uploads(self):
        if not shutil.which('ffmpeg'): self.skipTest('FFmpeg required')
        video=runpy.run_path(str(Path(__file__).resolve().parents[1]/'examples/integrated.py'))['VIDEO']
        cpu=np.asarray(video.frame(6,backend='cpu')).astype(int)
        gpu=np.asarray(video.frame(6,backend='gpu')).astype(int)
        self.assertLess(np.mean(np.abs(cpu-gpu)),2)
        with tempfile.TemporaryDirectory() as directory:
            report={}
            output=render(video,Path(directory)/'integrated.mp4',backend='gpu',
                          encoder='cpu',report=report)
            self.assertEqual(verify(video,output)['decode'],'ok')
            self.assertEqual(report['gpu_native_scene_paints'],0)
            self.assertEqual(report['gpu_raster_scene_uploads'],video.frame_count)
            self.assertIn('CPU raster/upload',report['gpu_scene_fallback'])

    def test_scene_graph_rig_uses_one_description_on_both_backends(self):
        graph=SceneGraph([Node('actor',Character(transform=Transform(40,230,.5)))],gpu_native=True)
        video=Video([Scene('rig',1,graph)],width=120,height=160,fps=1)
        from motionkit2d import Frame
        self.assertTrue(graph.supports_gpu(Frame(0,0,1,1,120,160)))
        cpu=np.asarray(video.frame(0)).astype(int)
        gpu=np.asarray(video.frame(0,backend='gpu')).astype(int)
        self.assertLess(np.mean(np.abs(cpu-gpu)),2)
        graph.nodes['actor'].opacity=.5
        self.assertFalse(graph.supports_gpu(Frame(0,0,1,1,120,160)))
        self.assertEqual(video.frame(0,backend='gpu').size,(120,160))

    def test_custom_transition_uses_gpu_source_painters(self):
        register_transition('test.gpu_blend',lambda a,b,p:Image.blend(a,b,p))
        video=Video([Scene('a',1,fill('red'),gpu_paint=fill('blue')),
                     Scene('b',1,fill('green'),Transition('test.gpu_blend',.3),
                           gpu_paint=fill('yellow'))],width=40,height=40,fps=10)
        self.assertEqual(video.frame(10,backend='gpu').getpixel((20,20)),(0,0,255))
        self.assertEqual(video.frame(12,backend='gpu').getpixel((20,20)),(255,255,0))

    def test_public_frame_backend_matches_gpu_renderer(self):
        video=Video([Scene('frame',.2,fill('#235A8C'))],width=64,height=48)
        self.assertEqual(video.frame(0,backend='gpu').tobytes(),self.gpu_frame(video,0).tobytes())
        with self.assertRaises(ValueError): video.frame(-1,backend='gpu')

    @classmethod
    def setUpClass(cls):
        info=gpu_info()
        if not info['available']: raise unittest.SkipTest(info['reason'])

    def gpu_frame(self,video,index):
        with GPUFrames(video) as gpu:
            return Image.frombytes('RGB',(video.width,video.height),gpu.frame(index))

    def test_legacy_upload_orientation_and_lanczos(self):
        def paint(im,f):
            rng=np.random.default_rng(173)
            pixels=rng.integers(0,256,(*im.size[::-1],3),dtype='uint8')
            im.paste(Image.fromarray(pixels))
            d=draw.draw(im)
            draw.rect(d,0,0,20,15,0,'#FF0000')
            draw.rect(d,40,25,24,23,0,'#00FF00')
        v=Video([Scene('orientation',.2,paint)],width=64,height=48)
        a=np.asarray(v.frame(0)).astype(int)
        b=np.asarray(self.gpu_frame(v,0)).astype(int)
        self.assertLessEqual(np.max(np.abs(a-b)),3)
        self.assertEqual(tuple(b[3,3]),(255,0,0))
        self.assertEqual(tuple(b[40,58]),(0,255,0))

    def test_native_shapes_text_layers_premultiplied_alpha(self):
        def paint(c,f):
            c.clear('#000000')
            d=draw.draw(c)
            draw.rect(d,0,0,32,24,0,'#FF0000')
            draw.oval(d,48,12,7,7,'#00FF00')
            draw.polygon(d,[(2,28),(28,28),(28,46),(16,36),(2,46)],'#0000FF')
            with c.layer(10,10) as layer:
                draw.rect(draw.draw(layer),0,0,10,10,0,(255,255,255,128))
                effects.sprite(c,layer,48,36)
            draw.text(c,45,36,'Á',8,c='#FF0000')
        v=Video([Scene('native',.2,fill('#000000'),gpu_paint=paint)],width=64,height=48)
        a=self.gpu_frame(v,0)
        self.assertEqual(a.getpixel((5,5)),(255,0,0))
        self.assertEqual(a.getpixel((48,12)),(0,255,0))
        self.assertEqual(a.getpixel((6,32)),(0,0,255))
        self.assertTrue(all(126<=c<=130 for c in a.getpixel((50,37))))

    def test_native_transition_clocks_and_random_access(self):
        for kind in ('crossfade','dip','slide'):
            def a(im,f): im.paste((f.local_index*20,0,0),(0,0,*im.size))
            def b(im,f): im.paste((0,f.local_index*20,0),(0,0,*im.size))
            v=Video([Scene('A',1,a,gpu_paint=a),
                     Scene('B',1,b,Transition(kind,.4,mode='overlap'),gpu_paint=b)],
                    width=64,height=48,fps=10)
            with GPUFrames(v) as gpu:
                for index in (9,6,15,7,6):
                    expected=np.asarray(v.frame(index)).astype(int)
                    actual=np.frombuffer(gpu.frame(index),dtype='uint8').reshape(48,64,3).astype(int)
                    self.assertLess(np.mean(np.abs(expected-actual)),1)


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg required')
class ExportTests(unittest.TestCase):
    def test_cpu_import_and_auto_render_without_gpu_extra(self):
        code='''import builtins, tempfile
from pathlib import Path
original_import=builtins.__import__
def guarded(name,*args,**kwargs):
    if name=='moderngl': raise ImportError('GPU extra intentionally absent')
    return original_import(name,*args,**kwargs)
builtins.__import__=guarded
from motionkit2d import Scene,Video,render,verify
v=Video([Scene('optional',.2,lambda im,f:None)],width=64,height=48,fps=10)
with tempfile.TemporaryDirectory() as temp:
    report={}
    output=render(v,Path(temp)/'cpu.mp4',backend='auto',encoder='cpu',report=report)
    assert report['backend']=='cpu'
    assert 'Install GPU support' in report['gpu_fallback']
    assert verify(v,output)['decode']=='ok'
'''
        result=subprocess.run([sys.executable,'-c',code],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)

    def test_auto_fallback_and_explicit_gpu_failure_preserve_destination(self):
        v=Video([Scene('fallback',.2,fill('#123456'))],width=64,height=48,fps=10)
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'fallback.mp4'
            report={}
            with patch('motionkit2d.gpu.GPUFrames',side_effect=GPUUnavailable('test unavailable')):
                render(v,path,backend='auto',encoder='cpu',report=report)
                self.assertEqual(report['backend'],'cpu')
                self.assertEqual(verify(v,path)['decode'],'ok')
                before=path.read_bytes()
                with self.assertRaises(GPUUnavailable): render(v,path,backend='gpu',encoder='cpu')
                self.assertEqual(path.read_bytes(),before)
                self.assertEqual(list(Path(temp).glob('.motionkit-*')),[])

    def test_parallel_spawn_preserves_frame_order(self):
        with tempfile.TemporaryDirectory() as temp:
            temp=Path(temp)
            project=temp/'project.py'
            project.write_text("from motionkit2d import Scene,Video\n"
                "def paint(im,f): im.paste((f.index*20,30,50),(0,0,*im.size))\n"
                "VIDEO=Video([Scene('workers',1,paint)],width=64,height=48,fps=10)\n",encoding='utf-8')
            import runpy
            v=runpy.run_path(str(project))['VIDEO']
            for backend in ('cpu','gpu') if gpu_info()['available'] else ('cpu',):
                report={}
                output=render(v,temp/f'parallel_{backend}.mp4',workers=2,project_path=project,
                              backend=backend,encoder='cpu',report=report)
                self.assertEqual(verify(v,output)['decode'],'ok')
                data=subprocess.check_output(['ffmpeg','-v','error','-i',str(output),
                        '-f','rawvideo','-pix_fmt','rgb24','pipe:1'])
                frames=np.frombuffer(data,dtype='uint8').reshape(10,48,64,3)
                np.testing.assert_allclose(frames[:,20,20,0],np.arange(10)*20,atol=5)
                self.assertEqual(report['workers'],2)


if __name__=='__main__': unittest.main()
