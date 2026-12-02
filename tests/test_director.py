"""Behavioral regression for the high-level API, manifest and signal processing."""
import copy
import json
from pathlib import Path
import random
import shutil
import subprocess
import tempfile
import unittest
import wave

import numpy as np
from PIL import Image

from motionkit2d import (Action, AnimatedText, Appearance, Attachment, AudioCue, Bedroom,
    Camera2D, Character, CharacterBuilder, Face, ManifestError, Node, Prop, Rect, SafeZone,
    Scene, SceneGraph, Transform, Transition, Video, analyze_samples, arrange, catalog,
    compile_episode, draw, effects, expression_transition, fit, load_manifest, render,
    stand, subtitle_timing, transition_names, register_transition, verify, action_names)
from motionkit2d.quality import validate_graph, validate_frames, validate_attachment, validate_audio, validate_glyphs
from motionkit2d.scene_graph import compose, inverse_point
from motionkit2d.visual_effects import EffectRegistry, chain, blur, vignette

ROOT=Path(__file__).resolve().parents[1]


def box(color,width=10,height=10):
    return lambda im,f:draw.rect(draw.draw(im),0,0,width,height,0,color)


class CharacterTests(unittest.TestCase):
    def test_builder_independent_appearance_and_render(self):
        builder=CharacterBuilder(outfit='hoodie',head_shape='oval',view='front',accessories=('glasses',))
        variants=[]
        for hairstyle in ('short','long','none','curly','bangs','bun','ponytail'):
            actor=builder.with_appearance(hairstyle=hairstyle).build(transform=Transform(100,250))
            im=Image.new('RGB',(400,600)); actor.draw(im,0); variants.append(im.tobytes())
        self.assertEqual(len(set(variants)),7)
        self.assertEqual(builder.appearance.hairstyle,'short')
        for config in ({'outfit':'bad'},{'build':float('nan')},{'accessories':('bad',)}):
            with self.assertRaises(ValueError): Appearance(**config)

    def test_face_transition_and_gaze_affect_pixels(self):
        before=Face('sad',gaze=(-1,0),tears=.7); after=Face('happy',gaze=(1,0))
        change=expression_transition(before,after,.5,start=1)
        self.assertEqual(change(0).values(),before.values())
        self.assertEqual(change(2).values(),after.values())
        middle=change(1.25)
        np.testing.assert_allclose(middle.values(),np.mean([before.values(),after.values()],axis=0))
        images=[]
        for face in (before,after,Face(blink=True),Face(gaze=(1,1))):
            actor=Character(face=face,transform=Transform(80,240))
            im=Image.new('RGB',(320,520)); actor.draw(im,0); images.append(im.tobytes())
        self.assertEqual(len(set(images)),4)

    def test_actions_are_finite_and_random_access(self):
        for name in action_names():
            clip=Action(name)
            for appearance in (Appearance(),Appearance(torso=1.3,legs=.8)):
                for t in (0,.17,.5,1.3):
                    pose=clip.pose(t,appearance)
                    self.assertEqual(pose.joints.keys(),stand().joints.keys())
                    self.assertTrue(np.isfinite(list(pose.joints.values())).all(),name)
                    self.assertEqual(pose,clip.pose(t,appearance))

    def test_perform_preserves_body_legs_and_overrides_arms(self):
        actor=Character().perform(body='walk',arms='texting',face='anxious')
        t=.23; j=actor.pose(t).joints; base=Action('walk').pose(t,actor.appearance).joints
        for key in ('hip','knee_left','knee_right','foot_left','foot_right'):
            self.assertEqual(j[key],base[key])
        self.assertNotEqual(j['hand_right'],base['hand_right'])
        self.assertEqual(actor.face(t).expression,'anxious')

    def test_phone_anchor_and_spatial_environment(self):
        actor=Character(transform=Transform(100,250,.8)).perform(body='walk',arms='texting')
        phone=Attachment(Prop(catalog.get('electronics.phone'),transform=Transform(scale=.2)), 'grip',actor,'hand_right',release=1)
        self.assertTrue(all(f.status=='PASS' for f in validate_attachment(phone,times=(0,.3,1))))
        room=Bedroom(width=640,height=360)
        actor.move_to(room.anchor('bedside')).sit_on(room.object('bed'))
        np.testing.assert_allclose(actor.anchor('hip',0),room.object('bed').anchor('seat',0))
        self.assertTrue(room.walk_regions[0].contains(room.anchor('center')))


class SceneGraphTests(unittest.TestCase):
    def test_bounded_opacity_group_matches_full_surface_with_clip(self):
        from unittest.mock import patch
        def painter(color,x):
            return lambda image,frame:draw.rect(draw.draw(image),x,0,20,20,0,color)
        def video(bounded):
            return Video([Scene('group',1,SceneGraph([
                Node('group',transform=Transform(50,20),opacity=.5),
                Node('red',painter('#FF0000',0),parent='group',
                     bounds=Rect(0,0,20,20) if bounded else None),
                Node('blue',painter('#0000FF',10),parent='group',
                     bounds=Rect(10,0,20,20) if bounded else None,
                     clip=Rect(10,0,14,20))
            ]))],width=100,height=100,fps=1,background=(0,0,0,0),alpha=True)
        expected=video(False).frame(0)
        with patch('motionkit2d.scene_graph.Image.new',wraps=Image.new) as created:
            actual=video(True).frame(0)
        self.assertEqual(actual.tobytes(),expected.tobytes())
        surfaces=[call.args[1] for call in created.call_args_list
                  if call.args and call.args[0]=='RGBA']
        self.assertTrue(surfaces)
        self.assertEqual(sum(size==(200,200) for size in surfaces),1,surfaces)

    def test_effect_padding_is_not_cut_by_group_bounds(self):
        from motionkit2d.visual_effects import blur
        def paint(image,frame):
            draw.rect(draw.draw(image),40,40,10,10,0,'#FFFFFF')
        graph=SceneGraph([Node('group',opacity=.5),
                          Node('blurred',paint,parent='group',bounds=Rect(40,40,10,10),
                               effects=(lambda image,t:blur(image,t,radius=3),))])
        image=Video([Scene('blur',1,graph)],width=100,height=100,fps=1,
                    background=(0,0,0,0),alpha=True).frame(0)
        self.assertGreater(image.getpixel((38,45))[3],0)

    def test_parent_order_visibility_and_topology_mutate_at_same_frame(self):
        def color(value):
            return lambda image,frame:draw.rect(draw.draw(image),0,0,10,10,0,value)
        red=Node('red',color('#FF0000'),parent='left')
        blue=Node('blue',color('#0000FF'),parent='left',z_index=1)
        graph=SceneGraph([Node('left',transform=Transform(10,10)),
                          Node('right',transform=Transform(30,10)),red,blue])
        video=Video([Scene('mutable',1,graph)],width=50,height=30,fps=1,
                    background='#000000')
        self.assertEqual(video.frame(0).getpixel((15,15)),(0,0,255))
        blue.parent='right'
        self.assertEqual(video.frame(0).getpixel((15,15)),(255,0,0))
        self.assertEqual(video.frame(0).getpixel((35,15)),(0,0,255))
        blue.parent='left';blue.z_index=-1
        self.assertEqual(video.frame(0).getpixel((15,15)),(255,0,0))
        red.visible=False
        self.assertEqual(video.frame(0).getpixel((15,15)),(0,0,255))
        blue.parent='missing'
        with self.assertRaisesRegex(ValueError,'Missing parent'): video.frame(0)

    def test_shared_graph_respects_each_video_viewport_and_camera(self):
        def paint(image,frame):
            draw.rect(draw.draw(image),20,20,10,10,0,'#FF0000')
        graph=SceneGraph([Node('group',opacity=.5),
                          Node('box',paint,parent='group',bounds=Rect(20,20,10,10))],
                         camera=Camera2D(40,40))
        small=Video([Scene('small',1,graph)],width=80,height=80,fps=1,
                    background=(0,0,0,0),alpha=True)
        large=Video([Scene('large',1,graph)],width=120,height=80,fps=1,
                    background=(0,0,0,0),alpha=True)
        self.assertEqual(small.frame(0).getpixel((25,25))[3],128)
        self.assertEqual(large.frame(0).getpixel((45,25))[3],128)
        self.assertEqual(large.frame(0).getpixel((25,25))[3],0)
        graph.camera=Camera2D(50,40)
        self.assertEqual(small.frame(0).getpixel((15,25))[3],128)
        self.assertEqual(large.frame(0).getpixel((35,25))[3],128)

    def test_explicit_legacy_pillow_callback_keeps_viewport_image_contract(self):
        from PIL import ImageDraw
        observed=[]
        def paint(image,frame):
            observed.append(image.size)
            ImageDraw.Draw(image).rectangle((20,20,40,40),fill='white')
        graph=SceneGraph([Node('legacy',paint,transform=Transform(5,0),
                               painter_mode='legacy')])
        image=Video([Scene('legacy',1,graph)],width=64,height=64,fps=1,
                    background='#000000').frame(0)
        self.assertEqual(observed,[(128,128)])
        self.assertEqual(image.getpixel((18,15)),(255,255,255))

    def test_deep_group_chain_renders_without_full_surface_per_group(self):
        nodes=[Node('0',transform=Transform(1,0))]
        nodes.extend(Node(str(i),parent=str(i-1),transform=Transform(1,0))
                     for i in range(1,500))
        def paint(image,frame):
            draw.rect(draw.draw(image),0,10,4,4,0,'#FFFFFF')
        nodes.append(Node('leaf',paint,parent='499',bounds=Rect(0,10,4,4)))
        video=Video([Scene('deep',1,SceneGraph(nodes))],width=600,height=40,fps=1,
                    background='#000000')
        self.assertGreater(video.frame(0).getpixel((502,12))[0],230)

    def test_group_opacity_applies_once_with_transparent_output(self):
        def color(value,x):
            return lambda image,frame:draw.rect(draw.draw(image),x,0,16,16,0,value)
        graph=SceneGraph([Node('group',opacity=.5),
                          Node('red',color('#FF0000',0),parent='group'),
                          Node('blue',color('#0000FF',8),parent='group')])
        video=Video([Scene('alpha group',1,graph)],width=32,height=32,fps=1,
                    background=(0,0,0,0),alpha=True)
        image=video.frame(0)
        self.assertEqual(image.getpixel((4,8))[3],128)
        self.assertEqual(image.getpixel((12,8))[3],128)

    def test_local_helper_painter_survives_translation_and_camera(self):
        def paint(image, frame):
            draw.rect(draw.draw(image), 150, 40, 20, 20, 0, '#FFFFFF')

        graph=SceneGraph([Node('box',paint,transform=Transform(-100,0))])
        video=Video([Scene('clipping',1,graph)],width=100,height=100,fps=1,background='#000000')
        self.assertEqual(video.frame(0).getpixel((60,50)),(255,255,255))
        graph.camera=Camera2D(45,50)
        self.assertEqual(video.frame(0).getpixel((65,50)),(255,255,255))

    def test_node_mutation_changes_same_frame(self):
        def paint(image, frame):
            draw.rect(draw.draw(image),0,0,10,10,0,'#FFFFFF')

        node=Node('box',paint,transform=Transform(10,10))
        graph=SceneGraph([node])
        video=Video([Scene('mutation',1,graph)],width=64,height=64,fps=1,background='#000000')
        original=video.frame(0)
        node.transform=Transform(30,10)
        changed=video.frame(0)
        self.assertEqual(original.getpixel((15,15)),(255,255,255))
        self.assertEqual(changed.getpixel((35,15)),(255,255,255))
        self.assertEqual(changed.getpixel((15,15)),(0,0,0))

    def test_local_helper_painter_negative_coordinates_and_parent(self):
        def paint(image, frame):
            draw.rect(draw.draw(image),-20,10,12,12,0,'#FFFFFF')

        graph=SceneGraph([Node('parent',transform=Transform(40,10)),
                          Node('box',paint,parent='parent',transform=Transform(0,10))])
        video=Video([Scene('negative',1,graph)],width=64,height=64,fps=1,background='#000000')
        self.assertEqual(video.frame(0).getpixel((25,35)),(255,255,255))
        graph.nodes['parent'].transform=Transform(50,10)
        self.assertEqual(video.frame(0).getpixel((35,35)),(255,255,255))

    def test_local_helper_painter_flip_scale_and_rotation(self):
        def paint(image, frame):
            draw.rect(draw.draw(image),150,40,20,20,0,'#FFFFFF')

        cases=((Transform(210,0,1,0,True),(50,50)),
               (Transform(-260,-50,2),(60,50)),
               (Transform(10,210,1,90),(60,50)))
        for transform,point in cases:
            with self.subTest(transform=transform):
                graph=SceneGraph([Node('box',paint,transform=transform)])
                image=Video([Scene('transform',1,graph)],width=100,height=100,fps=1,
                            background='#000000').frame(0)
                self.assertEqual(image.getpixel(point),(255,255,255))

    def test_local_helper_painter_camera_zoom_and_rotation(self):
        def paint(image,frame):
            draw.rect(draw.draw(image),150,40,20,20,0,'#FFFFFF')
        camera=Camera2D(50,50,1.5,30)
        graph=SceneGraph([Node('box',paint,transform=Transform(-100,0))],camera=camera)
        video=Video([Scene('camera',1,graph)],width=200,height=200,fps=1,
                    background='#000000')
        x,y=camera.world_to_screen((60,50),200,200)
        self.assertEqual(video.frame(0).getpixel((round(x),round(y))),(255,255,255))

    def test_local_helper_painter_clip_after_translation(self):
        def paint(image, frame):
            draw.rect(draw.draw(image),150,40,20,20,0,'#FFFFFF')

        graph=SceneGraph([Node('box',paint,transform=Transform(-100,0),
                               clip=Rect(150,40,10,20))])
        image=Video([Scene('clip',1,graph)],width=100,height=100,fps=1,
                    background='#000000').frame(0)
        self.assertEqual(image.getpixel((55,50)),(255,255,255))
        self.assertEqual(image.getpixel((65,50)),(0,0,0))

    def test_bounded_painter_matches_unbounded_visible_pixels(self):
        def paint(image,frame):
            draw.rect(draw.draw(image),150,40,20,20,0,'#FFFFFF')
        def frame(bounds):
            graph=SceneGraph([Node('box',paint,transform=Transform(-100,0),bounds=bounds)])
            return Video([Scene('bounds',1,graph)],width=100,height=100,fps=1,
                         background='#000000').frame(0)
        bounded=frame(Rect(150,40,20,20)); unbounded=frame(None)
        for point in ((45,50),(55,50),(65,50),(75,50)):
            self.assertEqual(bounded.getpixel(point),unbounded.getpixel(point))

    def test_transform_composition_inverse_with_reflection(self):
        for flip in (False,True):
            parent=Transform(30,90,1.7,30,flip); child=Transform(-20,10,.7,-20,True)
            total=compose(parent,child)
            for point in ((0,0),(3,7),(-9,20)):
                np.testing.assert_allclose(total.point(point),parent.point(child.point(point)),atol=1e-10)
                np.testing.assert_allclose(inverse_point(total,total.point(point)),point,atol=1e-10)

    def test_hierarchy_group_opacity_z_order_and_clip(self):
        graph=SceneGraph([Node('root',transform=Transform(20,20),opacity=.5),
            Node('red',box('#FF0000',20,20),parent='root',clip=Rect(0,0,10,20)),
            Node('blue',box('#0000FF',5,5),parent='root',transform=Transform(5,5),z_index=2)])
        image=Video([Scene('x',1,graph)],width=64,height=64).frame(0)
        self.assertTrue(120<=image.getpixel((23,23))[0]<=135)
        self.assertTrue(120<=image.getpixel((27,27))[2]<=135)
        self.assertEqual(image.getpixel((35,30)),draw.rgb('#07090B'))

    def test_character_negative_local_coordinates_survive_node_transform(self):
        graph=SceneGraph([Node('actor',Character(),transform=Transform(70,230))])
        image=Video([Scene('x',1,graph)],width=160,height=260).frame(0)
        self.assertNotEqual(image.getpixel((70,30)),draw.rgb('#07090B'))

    def test_camera_leaves_hud_still_and_world_moves(self):
        def graph(camera):
            return SceneGraph([Node('world',box('#FF0000'),transform=Transform(20,20)),
                Node('hud',box('#00FF00'),transform=Transform(50,5),screen_space=True)],camera=camera)
        a=Video([Scene('a',1,graph(Camera2D(32,32)))],width=64,height=64).frame(0)
        b=Video([Scene('b',1,graph(Camera2D(22,32)))],width=64,height=64).frame(0)
        self.assertEqual(a.getpixel((53,8)),b.getpixel((53,8)))
        self.assertEqual(a.getpixel((23,23)),(255,0,0))
        self.assertEqual(b.getpixel((33,23)),(255,0,0))
        self.assertNotEqual(a.getpixel((23,23)),b.getpixel((23,23)))

    def test_camera_coordinate_roundtrip_and_framing(self):
        camera=Camera2D(10,30,2,35)
        for point in ((0,0),(10,-20),(300,400)):
            np.testing.assert_allclose(camera.screen_to_world(camera.world_to_screen(point,640,360),640,360),point,atol=1e-10)
        b=[Rect(20,30,100,200),Rect(300,20,100,210)]
        camera=Camera2D().frame_subjects(b,640,360,padding=20)
        for bounds in b:
            for corner in (bounds.anchor(0,0),bounds.anchor(1,1)):
                x,y=camera.world_to_screen(corner,640,360)
                self.assertTrue(19.999<=x<=620.001 and 19.999<=y<=340.001)
        self.assertEqual(camera.impulse(2,start=0,duration=1),camera)

    def test_invalid_graph_rejected(self):
        for nodes in ([Node('x'),Node('x')],[Node('x',parent='missing')],
                      [Node('a',parent='b'),Node('b',parent='a')]):
            with self.assertRaises(ValueError): SceneGraph(nodes)

    def test_inferred_bounds_include_pose_and_intrinsic_transform(self):
        actor=Character(transform=Transform(20,230,.8)).perform(body='lie_down')
        graph=SceneGraph([Node('actor',actor,transform=Transform(10,10))])
        bounds=graph.world_bounds('actor',.5)
        for point in actor.pose(.5).joints.values():
            self.assertTrue(bounds.contains(compose(Transform(10,10),actor.world_transform(.5)).point(point)))


class AnimationTests(unittest.TestCase):
    def test_whisper_adapter_rejects_transcript_mismatch(self):
        from motionkit2d import WhisperWordAligner
        from unittest.mock import patch
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'audio.wav'; path.write_bytes(b'fixture')
            model=SimpleNamespace(transcribe=lambda *args,**kwargs:{'segments':[
                {'words':[{'word':' Hello','start':0.0,'end':.2},
                          {'word':' world','start':.3,'end':.6}]}]})
            fake=SimpleNamespace(load_model=lambda *args,**kwargs:model)
            with patch.dict('sys.modules',{'whisper':fake}):
                aligner=WhisperWordAligner(model='base.en',language='en')
                self.assertEqual(len(aligner.align(path,'Hello world')),2)
                with self.assertRaisesRegex(ValueError,'differs'):
                    aligner.align(path,'Hello there')

    def test_png_sequence_preserves_transparent_and_half_alpha(self):
        from motionkit2d import save_png_sequence, render_alpha, verify_alpha
        import tempfile
        from pathlib import Path
        def paint(image,frame):
            d=draw.draw(image)
            draw.rect(d,0,0,16,32,0,(255,0,0,128))
            draw.rect(d,24,0,8,32,0,(0,0,255,255))
        video=Video([Scene('alpha',1,paint)],width=32,height=32,fps=1,
                    background=(0,0,0,0),alpha=True)
        with tempfile.TemporaryDirectory() as directory:
            frames=save_png_sequence(video,Path(directory)/'frames')
            image=Image.open(frames/'0000.png')
            self.assertEqual(image.mode,'RGBA')
            self.assertEqual(image.getpixel((4,8))[3],128)
            self.assertEqual(image.getpixel((20,8))[3],0)
            self.assertEqual(image.getpixel((28,8))[3],255)
            if shutil.which('ffmpeg') and shutil.which('ffprobe'):
                encoded=render_alpha(video,Path(directory)/'alpha.webm')
                self.assertEqual(verify_alpha(video,encoded)['alpha_decode'],'ok')
                sound=Path(directory)/'tone.wav'
                with wave.open(str(sound),'wb') as audio:
                    audio.setnchannels(1); audio.setsampwidth(2); audio.setframerate(48000)
                    samples=(np.sin(np.arange(48000)*2*np.pi*440/48000)*8000).astype('<i2')
                    audio.writeframes(samples.tobytes())
                with_audio=Video(video.scenes,width=32,height=32,fps=1,
                                 background=(0,0,0,0),alpha=True,audio=(AudioCue(sound),))
                encoded=render_alpha(with_audio,Path(directory)/'alpha-audio.webm')
                self.assertEqual(verify_alpha(with_audio,encoded)['audio_streams'],1)
        with self.assertRaises(ValueError):
            render(video,Path('output/never-write.mp4'))

    def test_karaoke_uses_reviewed_word_timestamps(self):
        from motionkit2d import WordTiming, load_word_timings
        text=AnimatedText('Xin chào',preset='karaoke',enter=0,hold=2,exit=0,
                          x=0,y=0,width=180,height=80,size=24,
                          word_timings=(WordTiming('Xin',.1,.5,'reviewed'),
                                        WordTiming('chào',.8,1.2,'reviewed')))
        def rendered(t):
            image=Image.new('RGB',(360,160))
            text.draw(image,t)
            return image.tobytes()
        self.assertEqual(rendered(.2),rendered(.7))
        self.assertNotEqual(rendered(.7),rendered(.9))
        with self.assertRaises(ValueError):
            AnimatedText('Xin chào',word_timings=(WordTiming('Xin',.1,.9),
                                                 WordTiming('chào',.8,1.2)))
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'timings.json'
            path.write_text(json.dumps([{'text':'Xin','start':.1,'end':.5,'source':'reviewed'},
                                        {'text':'chào','start':.8,'end':1.2,'source':'reviewed'}],ensure_ascii=False),encoding='utf-8')
            self.assertEqual(load_word_timings(path),text.word_timings)

    def test_karaoke_offset_punctuation_silence_and_source(self):
        from motionkit2d import WordTiming
        text=AnimatedText('Xin, chào!',preset='karaoke',enter=0,hold=2,exit=0,
                          start=1,x=0,y=0,width=220,height=80,size=24,
                          word_timings=(WordTiming('Xin,',.1,.5,'reviewed'),
                                        WordTiming('chào!',.8,1.2,'tts')))
        def image(t):
            result=Image.new('RGB',(440,160))
            text.draw(result,t)
            return result.tobytes()
        self.assertEqual(image(.99),Image.new('RGB',(440,160)).tobytes())
        self.assertEqual(image(1.2),image(1.7))
        self.assertNotEqual(image(1.7),image(1.8))
        with self.assertRaises(ValueError): WordTiming('x',0,1,'unknown')

    def test_vietnamese_tts_reference_changes_highlight_on_frame(self):
        from motionkit2d import load_word_timings
        reference=Path(__file__).resolve().parents[1]/'verification/speech_vi.json'
        timings=load_word_timings(reference)
        self.assertEqual([word.text for word in timings],['Xin','chào','bạn'])
        self.assertTrue(all(word.source=='tts' for word in timings))
        text=AnimatedText('Xin chào bạn',preset='karaoke',enter=0,hold=2,exit=0,
                          x=0,y=0,width=260,height=80,size=24,word_timings=timings)
        def frame(index):
            image=Image.new('RGB',(520,160))
            text.draw(image,index/30)
            return image.tobytes()
        self.assertNotEqual(frame(11),frame(12))
        self.assertNotEqual(frame(18),frame(19))

    def test_easing_endpoints_and_overshoot(self):
        for ease in ('back','bounce','elastic','spring'):
            self.assertAlmostEqual(effects.curve(0,ease),0)
            self.assertAlmostEqual(effects.curve(1,ease),1)
        self.assertGreater(max(effects.curve(x/100,'back') for x in range(101)),1)
        for x in np.linspace(0,1,20):
            self.assertTrue(effects.tween(x,0,1,'#000000','#FFFFFF',ease='elastic').startswith('#'))

    def test_all_transition_endpoints_and_custom(self):
        register_transition('test.checker',lambda a,b,p:Image.blend(a,b,p))
        a=Image.new('RGB',(80,48),'red'); b=Image.new('RGB',(80,48),'blue')
        for kind in transition_names():
            tr=Transition(kind)
            self.assertEqual(tr.combine(a,b,0).tobytes(),a.tobytes(),kind)
            self.assertEqual(tr.combine(a,b,1).tobytes(),b.tobytes(),kind)
            self.assertEqual(tr.combine(a,b,.5).size,a.size)

    def test_effect_chain_registry_and_alpha(self):
        registry=EffectRegistry(); registry.register('project.blur',blur)
        source=Image.new('RGBA',(40,40)); source.paste((255,0,0,255),(10,10,30,30))
        result=chain(registry.create('project.blur',radius=1),vignette)(source,0)
        self.assertEqual(result.getpixel((0,0))[3],0)
        self.assertGreater(result.getpixel((9,20))[3],0)
        with self.assertRaises(ValueError): registry.register('project.blur',blur)

    def test_text_unicode_timing_and_random_access(self):
        for preset in ('typewriter','word','karaoke','kinetic_slam','ghost_echo','fade'):
            text=AnimatedText('Đa\u0323̆ng Minh Ta\u0300i',preset=preset,x=10,y=10,width=280,height=100,size=26,stroke=1)
            snapshots={}
            for t in (0,.1,.2,1,2.49,2.5):
                im=Image.new('RGB',(600,240)); text.draw(im,t); snapshots[t]=im.tobytes()
            for t in reversed(snapshots):
                im=Image.new('RGB',(600,240)); text.draw(im,t)
                self.assertEqual(im.tobytes(),snapshots[t])
            self.assertNotEqual(snapshots[1],snapshots[2.5])
        cues=subtitle_timing('Một hai ba bốn năm sáu bảy tám chín',words_per_line=4)
        self.assertEqual(len(cues),3)
        self.assertEqual(cues[0].end,cues[1].start)

    def test_composition_and_qc_detect_actual_failures(self):
        safe=SafeZone(.1,.05,.2,.2).rect(1000,500)
        self.assertEqual(safe,Rect(100,25,700,375))
        cells=arrange(4,safe,columns=2)
        transform=fit(Rect(-10,-20,100,200),cells[0])
        self.assertTrue(cells[0].contains(transform.point((-10,-20))))
        graph=SceneGraph([Node('actor',bounds=Rect(0,0,50,50)),
            Node('text',AnimatedText('Đọc nhanh quá nhiều chữ',width=120,height=100,hold=.1,size=12),bounds=Rect(0,0,120,100),role='text')])
        findings=validate_graph(graph,100,100)
        self.assertTrue({'safe_zone','reading_time','text_overlap'}<={f.check for f in findings if f.status=='FAIL'})
        frames=validate_frames([Image.new('RGB',(10,10)),Image.new('RGB',(10,10),'white')])
        self.assertEqual({f.check for f in frames},{'black_frame','flash','motion_jump'})
        glyph=validate_glyphs('Tiếng Việt',draw.FONT_DIR/'LiberationSans-Regular.ttf')
        self.assertIn(glyph.status,{'PASS','NOT TESTED'})


class ManifestTests(unittest.TestCase):
    def test_json_demo_random_access(self):
        video=load_manifest(ROOT/'examples'/'episode.json')
        self.assertEqual(video.frame_count,132)
        indices=[0,24,60,65,72,90,131]
        expected={i:video.frame(i).tobytes() for i in indices}
        random.Random(42).shuffle(indices)
        for i in indices: self.assertEqual(video.frame(i).tobytes(),expected[i])

    def test_manifest_errors_paths_presets_and_tracks(self):
        data={'schema_version':1,'video':{'width':64,'height':64,'fps':10},'scenes':[{'seconds':1,'nodes':[{'id':'x','type':'prop','asset':'food.cup'}]}]}
        for modify in (lambda d:d.update(schema_version=2),lambda d:d.update(unknown=1),
            lambda d:d['scenes'][0]['nodes'][0].update(asset='unknown.asset'),
            lambda d:d['scenes'][0]['nodes'][0].update(preset_ref='missing'),
            lambda d:d['scenes'][0]['nodes'][0].update(parent='missing'),
            lambda d:d['scenes'][0]['nodes'][0].update(transform={'scale':-1})):
            bad=copy.deepcopy(data); modify(bad)
            with self.assertRaises(ManifestError): compile_episode(bad)
        data['audio']=[{'path':'sound.wav'}]
        video=compile_episode(data,base_dir=ROOT/'examples')
        self.assertEqual(video.audio[0].path,ROOT/'examples'/'sound.wav')
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'bad.json'
            for text in ('{"schema_version":1,"schema_version":1}','{"schema_version":NaN}'):
                path.write_text(text,encoding='utf-8')
                with self.assertRaises(ManifestError): load_manifest(path)

    def test_manifest_attachment_inherits_nested_target_transform(self):
        data={'schema_version':1,'video':{'width':300,'height':300},'scenes':[{'seconds':1,'nodes':[
            {'id':'group','transform':{'x':80,'y':260,'rotation':12,'scale':.8}},
            {'id':'actor','type':'character','parent':'group','perform':{'body':'walk','arms':'texting'}},
            {'id':'phone','type':'prop','asset':'electronics.phone','transform':{'scale':.2},
             'attach':{'target':'actor','anchor':'hand_right','child_anchor':'grip','release':.7}}]}]}
        video=compile_episode(data); graph=video.scenes[0].paint
        phone=graph.nodes['phone'].content; actor=graph.bind('actor')
        for t in (0,.2,.7): np.testing.assert_allclose(phone.anchor('grip',t),actor.anchor('hand_right',t),atol=1e-8)
        self.assertEqual(phone.world_transform(.7),phone.world_transform(1))

    def test_external_catalog_requires_explicit_adapter(self):
        from motionkit2d import PresetLibrary
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'catalog.json'
            path.write_text(json.dumps({'category':'characters','presets':[{'id':'project.actor','capability':'reusable','params':{'appearance':{'hairstyle':'bun'}}}]}),encoding='utf-8')
            library=PresetLibrary().load_catalog(path)
            with self.assertRaises(ValueError): library.resolve('project.actor')
            library.register_adapter('characters',lambda p:CharacterBuilder(**p['params']['appearance']).build())
            self.assertEqual(library.resolve('project.actor').appearance.hairstyle,'bun')
            self.assertTrue(library.describe()[0]['adapter_registered'])


class SignalTests(unittest.TestCase):
    def test_click_beat_estimate_and_silence(self):
        rate=22050; pcm=np.zeros(rate*5)
        for time in np.arange(.25,5,.5):
            start=round(time*rate); pcm[start:start+220]=np.hanning(220)*.9
        result=analyze_samples(pcm,rate)
        self.assertAlmostEqual(result['beats'].bpm,120,delta=2)
        self.assertAlmostEqual(result['beats'].nearest(1.3),1.25,delta=.03)
        self.assertEqual(result['clipped_samples'],0)
        silent=analyze_samples(np.zeros(rate),rate)
        self.assertIsNone(silent['beats'].bpm)
        self.assertEqual(silent['beats'].times,())


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg required')
class ExportTests(unittest.TestCase):
    def test_audio_trim_loop_envelope_fades_and_voice_duck(self):
        with tempfile.TemporaryDirectory() as folder:
            folder=Path(folder); rate=48000
            tone=(np.sin(np.arange(rate)*2*np.pi*440/rate)*10000).astype('<i2')
            path=folder/'tone.wav'
            with wave.open(str(path),'wb') as file:
                file.setparams((1,2,rate,0,'NONE','not compressed')); file.writeframes(tone.tobytes())
            video=Video([Scene('audio',2,box('#808080'))],width=64,height=64,fps=10,audio=[
                AudioCue(path,volume=.5,source_offset=.2,duration=.4,loop=True,kind='bgm',ducking=.2,fade_in=.15,fade_out=.2,envelope=((0,1),(2,.8))),
                AudioCue(path,start=.6,volume=0,duration=.5,kind='voice')])
            output=render(video,folder/'mixed.mp4',backend='cpu',encoder='cpu')
            verify(video,output,audio=True)
            raw=subprocess.check_output(['ffmpeg','-v','error','-i',str(output),'-vn','-f','f32le','-ar',str(rate),'-ac','1','pipe:1'])
            pcm=np.frombuffer(raw,dtype='<f4')
            rms=lambda a,b:float(np.sqrt(np.mean(pcm[round(a*rate):round(b*rate)]**2)))
            self.assertGreater(rms(.3,.5),4*rms(.7,.9))
            self.assertGreater(rms(1.2,1.4),3*rms(.7,.9))
            self.assertLess(rms(.01,.04),rms(.3,.5)*.4)
            self.assertLess(rms(1.96,1.99),rms(1.2,1.4)*.4)
            self.assertEqual(validate_audio(output)[0].status,'PASS')

    def test_clipping_does_not_cancel_between_stereo_channels(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'stereo.wav'
            pcm=np.tile(np.array([32767,-32768],dtype='<i2'),(4800,1))
            with wave.open(str(path),'wb') as file:
                file.setparams((2,2,48000,0,'NONE','not compressed')); file.writeframes(pcm.tobytes())
            self.assertEqual(validate_audio(path)[0].status,'FAIL')

    def test_overlapping_voice_windows_duck_once_and_fade_to_zero(self):
        with tempfile.TemporaryDirectory() as folder:
            folder=Path(folder); rate=48000
            path=folder/'tone.wav'
            pcm=(np.sin(np.arange(rate)*2*np.pi*440/rate)*10000).astype('<i2')
            with wave.open(str(path),'wb') as file:
                file.setparams((1,2,rate,0,'NONE','not compressed')); file.writeframes(pcm.tobytes())
            video=Video([Scene('x',1,box('#808080'))],width=40,height=40,fps=10,audio=[
                AudioCue(path,volume=.5,kind='bgm',ducking=.4),
                AudioCue(path,start=.2,volume=0,duration=.5,kind='voice'),
                AudioCue(path,start=.4,volume=0,duration=.5,kind='voice')])
            output=render(video,folder/'duck.mp4',backend='cpu',encoder='cpu')
            raw=subprocess.check_output(['ffmpeg','-v','error','-i',str(output),'-vn','-ac','1','-ar',str(rate),'-f','f32le','pipe:1'])
            values=np.frombuffer(raw,dtype='<f4')
            rms=lambda a,b:float(np.sqrt(np.mean(values[round(a*rate):round(b*rate)]**2)))
            self.assertAlmostEqual(rms(.28,.35)/rms(.5,.6),1,delta=.1)

    def test_json_parallel_render_cli_and_decode(self):
        with tempfile.TemporaryDirectory() as folder:
            folder=Path(folder); manifest=folder/'episode.json'
            data={'schema_version':1,'video':{'width':80,'height':64,'fps':10},'scenes':[{'seconds':.5,'nodes':[{'id':'cup','type':'prop','asset':'food.cup','transform':{'scale':.5}}]}]}
            manifest.write_text(json.dumps(data),encoding='utf-8')
            output=folder/'episode.mp4'
            completed=subprocess.run([__import__('sys').executable,'-m','motionkit2d',str(manifest),'--output',str(output),
                '--workers','2','--backend','cpu','--encoder','cpu'],capture_output=True,text=True)
            self.assertEqual(completed.returncode,0,completed.stderr)
            self.assertEqual(verify(load_manifest(manifest),output)['decode'],'ok')


class GPUCompatibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from motionkit2d import gpu_info
        info=gpu_info()
        if not info['available']: raise unittest.SkipTest(info['reason'])

    def test_new_transition_composes_selected_gpu_source_frames(self):
        from motionkit2d.gpu import GPUFrames
        video=Video([Scene('a',1,box('#AABBCC',50,40)),
            Scene('b',1,box('#DDAACC',35,40),Transition('iris',.4,mode='overlap'))],width=80,height=64,fps=10)
        with GPUFrames(video) as gpu:
            for i in (6,7,9):
                observed=np.asarray(Image.frombytes('RGB',(80,64),gpu.frame(i))).astype(int)
                expected=np.asarray(video.frame(i)).astype(int)
                self.assertLess(np.mean(np.abs(observed-expected)),5)


if __name__=='__main__': unittest.main()
