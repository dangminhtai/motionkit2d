"""Behavioral acceptance: geometry, pixels, transition clocks and decoded audio."""
import importlib.util
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave
from uuid import uuid4

import numpy as np
from PIL import Image

from motionkit2d import (Appearance, Asset, Attachment, AudioCue, Character, Cues,
    Layout, Prop, Registry, Scene, Transform, Transition, Video, catalog, draw,
    pose_transition, reach, render, sit, stand, text_block, verify, walk)

EXAMPLES=Path(__file__).resolve().parents[1]/'examples'
spec=importlib.util.spec_from_file_location('classroom',EXAMPLES/'classroom.py')
classroom=importlib.util.module_from_spec(spec)
spec.loader.exec_module(classroom)


class RigTests(unittest.TestCase):
    def assertPoint(self,a,b):
        np.testing.assert_allclose(a,b,atol=1e-8,rtol=0)

    def test_transform_known_coordinates(self):
        self.assertPoint(Transform(10,20,2,90,True).point((3,4)),(18,26))

    def test_anchors_follow_pose_scale_rotation_flip(self):
        for scale in (.5,1,1.7):
            for angle in (-35,0,90):
                for flip in (False,True):
                    actor=Character(pose=lambda t:reach(walk(t),(40,-145)),
                                    transform=Transform(200,300,scale,angle,flip))
                    bag=Attachment(Prop(catalog.get('school.backpack'),
                        transform=Transform(scale=.7,rotation=12,flip=True)),
                        'handle',actor,'hand_right',release=1)
                    for t in (0,.3,.99,1):
                        self.assertPoint(bag.anchor('handle',t),actor.anchor('hand_right',t))
                    self.assertEqual(bag.world_transform(1),bag.world_transform(3))
                    self.assertPoint(bag.anchor('handle',1-1e-10),bag.anchor('handle',1))

    def test_release_on_seat_and_hand_withdraws(self):
        for w,h in ((960,540),(540,960)):
            video=classroom.make_classroom(w,h)
            c=video.classroom; release=c['cues']['release']
            self.assertPoint(c['bag'].anchor('bottom',release),c['chairs'][0].anchor('seat',release))
            self.assertPoint(c['bag'].anchor('handle',release),c['actor'].anchor('hand_right',release))
            # Compare exact release time and its left limit for positional continuity.
            self.assertPoint(c['bag'].anchor('handle',release-1e-10),c['bag'].anchor('handle',release))
            self.assertEqual(c['bag'].world_transform(release),c['bag'].world_transform(release+2))
            self.assertGreater(np.linalg.norm(np.array(c['actor'].anchor('hand_right',release+.6))-
                                             c['bag'].anchor('handle',release+.6)),10)
            self.assertAlmostEqual(c['actor'].anchor('hip',7)[1],c['chairs'][1].anchor('seat',7)[1])
            self.assertAlmostEqual(c['actor'].anchor('foot_right',7)[1],c['chairs'][1].anchor('feet',7)[1])

    def test_cue_change_updates_entire_interaction(self):
        cues=Cues(arrive=2.4,release=4,leave=4.8,sit=6.9,end=8.5)
        v=classroom.make_classroom(cues=cues,audio_path='test.wav')
        c=v.classroom
        self.assertEqual(c['bag'].release,4)
        self.assertEqual(v.audio[0].start,4)
        self.assertPoint(c['actor'].anchor('hand_right',4),c['bag'].anchor('handle',4))
        self.assertPoint(c['bag'].anchor('bottom',4),c['chairs'][0].anchor('seat',4))

    def test_random_frame_pixels_equal_sequential(self):
        for w,h in ((960,540),(540,960)):
            video=classroom.make_classroom(w,h)
            k=round(video.classroom['cues']['release']*video.fps)
            indices=list(range(k-3,k+5))
            expected={i:video.frame(i).tobytes() for i in indices}
            random.Random(9).shuffle(indices)
            for i in indices:
                self.assertEqual(expected[i],video.frame(i).tobytes())

    def test_pose_boundaries_and_hold(self):
        a,b=stand(),sit()
        self.assertEqual(pose_transition(1,1,2,a,b),a)
        self.assertEqual(pose_transition(2,1,2,a,b),b)
        self.assertEqual(pose_transition(9,1,2,a,b),b)
        for key,point in b.joints.items():
            self.assertPoint(pose_transition(2-1e-7,1,2,a,b).joints[key],point)

    def test_registry_custom_prop(self):
        registry=Registry()
        asset=registry.register(Asset('project.book',(30,20),{'grip':(2,10)},
            lambda im,color:draw.rect(draw.draw(im),0,0,30,20,2,color),{'color':'#FF0000'}))
        prop=Prop(asset,transform=Transform(100,200,2,90))
        self.assertPoint(prop.anchor('grip',0),(120,196))
        im=Image.new('RGB',(400,500))
        prop.draw(im,0)
        self.assertIsNotNone(im.getbbox())
        self.assertEqual(registry.describe()[0]['package'],'project')
        with self.assertRaises(ValueError):
            registry.register(asset)


class TimelineLayoutTests(unittest.TestCase):
    def test_moving_overlap_boundary_clocks(self):
        for kind in ('crossfade','dip','slide'):
            calls=[]
            def a(im,f):
                calls.append(('a',f.index,f.local_index))
                im.paste((f.local_index*20,0,0),(0,0,*im.size))
            def b(im,f):
                calls.append(('b',f.index,f.local_index))
                im.paste((0,f.local_index*20,0),(0,0,*im.size))
            v=Video([Scene('A',1,a),Scene('B',1,b,Transition(kind,.4,mode='overlap'))],
                    width=40,height=40,fps=10)
            self.assertEqual(v.frame_count,16)
            self.assertEqual(v.starts,(0,6))
            self.assertEqual(v.frame(6).getpixel((20,20)),(120,0,0))
            self.assertEqual(v.frame(9).getpixel((20,20)),(0,60,0))
            self.assertIn(('a',6,6),calls)
            self.assertIn(('a',9,9),calls)
            self.assertIn(('b',9,3),calls)
            v.frame(15)
            self.assertIn(('b',15,9),calls)

    def test_no_triple_overlap(self):
        paint=lambda im,f:None
        with self.assertRaises(ValueError):
            Video([Scene('a',1,paint),Scene('b',1,paint,Transition(seconds=.8,mode='overlap')),
                   Scene('c',1,paint,Transition(seconds=.8,mode='overlap'))],fps=10)

    def test_vietnamese_wrapping_and_bounds(self):
        for w,h in ((960,540),(540,960)):
            layout=Layout(w,h)
            for text in (classroom.CAPTION,'Tiếng Việt: Trường học, Nguyễn, Đặng. '*15,
                         'nghiêng'*80,'Đa\u0323̆ng Minh Ta\u0300i\nDòng thứ hai'):
                block=text_block(text,layout.safe.width,240,size=30,min_size=10)
                self.assertLessEqual(block.width,layout.safe.width)
                self.assertLessEqual(block.height,240)
                for line in block.lines:
                    self.assertLessEqual(draw.font(block.size,'sans').getlength(line)/draw.S,layout.safe.width)
            self.assertEqual(len(text_block('Một\nHai',300,200).lines),2)
            # Check actual raster bounds as well as measured text metadata.
            block=text_block(classroom.CAPTION,layout.safe.width,200,size=30)
            raster=Image.new('RGB',(w*draw.S,h*draw.S))
            block.draw(raster,layout.safe.x,layout.safe.y)
            x0,y0,x1,y1=raster.getbbox()
            self.assertGreaterEqual(x0,layout.safe.x*draw.S-1)
            self.assertGreaterEqual(y0,layout.safe.y*draw.S-1)
            self.assertLessEqual(x1,(layout.safe.x+block.width)*draw.S+1)
            self.assertLessEqual(y1,(layout.safe.y+block.height)*draw.S+1)
            c=classroom.make_classroom(w,h).classroom
            self.assertTrue(layout.safe.contains(c['caption_origin']))
            x,y=c['caption_origin']
            self.assertTrue(layout.safe.contains((x+c['caption'].width,y+c['caption'].height)))
            for t in (0,1,2.4,3.6,4.3,5.5,7):
                for point in c['actor'].pose(t).joints.values():
                    self.assertTrue(layout.safe.contains(c['actor'].world_transform(t).point(point)))
                for prop in (*c['chairs'],c['bag'],c['board']):
                    base=prop.child if isinstance(prop,Attachment) else prop
                    pw,ph=base.asset.size
                    for corner in ((0,0),(pw,0),(0,ph),(pw,ph)):
                        self.assertTrue(layout.safe.contains(prop.world_transform(t).point(corner)))
        with self.assertRaises(ValueError):
            text_block('Quá dài',1,1)


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg required')
class AudioTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform=='win32','Windows file inheritance regression')
    def test_export_inherits_destination_permissions(self):
        # mkdir (unlike TemporaryDirectory on Windows) inherits the workspace
        # DACL, representative of user-visible deliverables under output/.
        folder=Path.cwd()/('acl-regression-'+uuid4().hex)
        folder.mkdir()
        probe=folder/'ordinary.txt'
        path=folder/'film.mp4'
        try:
            probe.write_text('inherit directory ACL',encoding='utf-8')
            video=Video([Scene('ACL',.2,lambda im,f:None)],width=40,height=40,fps=10)
            render(video,path)
            def dacl(file):
                lines=subprocess.check_output(['icacls',str(file)],text=True).splitlines()
                return (lines[0][len(str(file)):].strip(),
                        *(line.strip() for line in lines[1:] if line.strip() and
                          not line.startswith('Successfully processed')))
            self.assertEqual(dacl(path),dacl(probe),
                             'Export must inherit output ACL, not private staging ACL')
            self.assertEqual(verify(video,path)['decode'],'ok')
        finally:
            for file in (probe,path):
                file.unlink(missing_ok=True)
            folder.rmdir()

    def test_delayed_mixed_audio_waveform(self):
        with tempfile.TemporaryDirectory() as temp:
            temp=Path(temp)
            rate=48000
            tone=(np.sin(np.arange(rate//5)*2*np.pi*440/rate)*12000).astype('<i2')
            wav=temp/'tone.wav'
            with wave.open(str(wav),'wb') as file:
                file.setparams((1,2,rate,0,'NONE','not compressed'))
                file.writeframes(tone.tobytes())
            v=Video([Scene('tone',1.2,lambda im,f:None)],width=64,height=64,fps=10,
                    audio=[AudioCue(wav,.4,.5),AudioCue(wav,.8,.25)])
            path=render(v,temp/'mixed.mp4')
            self.assertEqual(verify(v,path,audio=True)['decode'],'ok')
            pcm=subprocess.check_output(['ffmpeg','-v','error','-i',str(path),'-vn',
                '-f','f32le','-ac','1','-ar',str(rate),'pipe:1'])
            samples=np.frombuffer(pcm,dtype='<f4')
            def rms(start,end):
                return float(np.sqrt(np.mean(samples[round(start*rate):round(end*rate)]**2)))
            self.assertLess(rms(.1,.35),.001)
            self.assertGreater(rms(.43,.56),.08)
            self.assertLess(rms(.65,.75),.002)
            self.assertGreater(rms(.83,.96),.04)
            self.assertAlmostEqual(rms(.43,.56)/rms(.83,.96),2,delta=.15)
            for start in (.4,.8):
                window=samples[round((start-.05)*rate):round((start+.05)*rate)]
                onset=(start-.05)+np.flatnonzero(np.abs(window)>.02)[0]/rate
                self.assertAlmostEqual(onset,start,delta=.01)
            # Legacy --audio source equivalent still supported.
            legacy=Video([Scene('legacy',.4,lambda im,f:None)],width=40,height=40,fps=10)
            verify(legacy,render(legacy,temp/'legacy.mp4',audio=wav),audio=True)


if __name__=='__main__':
    unittest.main()
