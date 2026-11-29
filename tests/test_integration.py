import unittest
from motionkit2d import Rect
from motionkit2d.constraints import MotionPath, find_path, contain, align


class SpatialTests(unittest.TestCase):
    def test_route_around_thin_wall(self):
        obstacle=Rect(49,0,2,70)
        path=find_path((0,0),(100,0),Rect(0,0,100,100),[obstacle])
        self.assertGreaterEqual(max(y for x,y in path),80)
        motion=MotionPath(path,speed=10)
        self.assertEqual(motion(-1),path[0])
        self.assertEqual(motion(999),path[-1])
        self.assertEqual(motion(2),motion(2))

    def test_constraints_and_unreachable(self):
        self.assertEqual(contain(Rect(-3,4,10,10),Rect(0,0,20,20)).x,3)
        self.assertEqual(align(Rect(0,0,10,10),Rect(10,10,10,10)).point((0,0)),(10,10))
        with self.assertRaises(ValueError): find_path((0,0),(100,0),Rect(0,0,100,100),[Rect(49,0,2,100)])


class DynamicsTests(unittest.TestCase):
    def test_morph_changes_geometry(self):
        from motionkit2d import morph_polygon
        a=((0,0),(10,0),(10,10)); b=((0,0),(20,0),(5,20))
        self.assertEqual(morph_polygon(a,b,.5),((0,0),(15,0),(7.5,15)))
        with self.assertRaises(ValueError): morph_polygon(a,b[:2],.5)

    def test_physics_and_random_access_particles(self):
        from motionkit2d import Ballistic, Emitter, spring
        body=Ballistic((0,0),(10,0),(0,100))
        self.assertEqual(body(1),(10,50))
        for t in (1,2,.5): self.assertLessEqual(body.bounce(t,floor_y=20)[1],20)
        for damping in (.3,1,2):
            self.assertAlmostEqual(spring(0,damping=damping),0)
            self.assertAlmostEqual(spring(10,damping=damping),1,places=5)
        emitter=Emitter(seed=17,burst=5,stop=.5)
        expected=emitter.particles(.7); emitter.particles(.9)
        self.assertEqual(emitter.particles(.7),expected)
        self.assertEqual(emitter.particles(3),())


class MixerTests(unittest.TestCase):
    def test_beat_track(self):
        from motionkit2d import BeatTrack, BeatMap
        track=BeatTrack(BeatMap((0,.5,1),120),(0,10,0),ease='linear')
        self.assertEqual(track(.25),5)

    def test_mix_loudness_and_explicit_speech_provider(self):
        import tempfile, wave
        from pathlib import Path
        import numpy as np
        from motionkit2d import SpeechSynthesizer, mix_audio, AudioCue, loudness, normalize_audio
        def provider(text,path):
            samples=(np.sin(np.arange(144000)*2*np.pi*440/48000)*4000).astype('<i2')
            with wave.open(str(path),'wb') as file:
                file.setparams((1,2,48000,0,'NONE','not compressed')); file.writeframes(samples.tobytes())
        with tempfile.TemporaryDirectory() as folder:
            folder=Path(folder)
            voice=SpeechSynthesizer(provider).synthesize('Hello',folder/'voice.wav')
            mixed=mix_audio([AudioCue(voice,volume=.5)],folder/'mix.wav',seconds=3)
            mastered=normalize_audio(mixed,folder/'master.wav')
            self.assertAlmostEqual(loudness(mastered)['input_i'],-16,delta=1)
            with wave.open(str(mixed),'rb') as file: self.assertEqual(file.getnframes(),144000)
            # Invalid provider must not damage an existing destination.
            before=voice.read_bytes()
            with self.assertRaises(Exception): SpeechSynthesizer(lambda text,path:path.write_bytes(b'bad')).synthesize('x',voice)
            self.assertEqual(voice.read_bytes(),before)


class CompilerIntegrationTests(unittest.TestCase):
    def test_includes_presets_cycles_and_preflight(self):
        import tempfile
        from pathlib import Path
        from motionkit2d import save_manifest, load_manifest, preflight, ManifestError
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)
            save_manifest({'cup':{'type':'prop','asset':'food.cup'}},p/'presets.json')
            child={'schema_version':1,'preset_files':['presets.json'],'scenes':[{'seconds':1,'nodes':[{'id':'cup','preset_ref':'cup'}]}]}
            save_manifest(child,p/'child.json')
            save_manifest({'schema_version':1,'includes':['child.json'],'video':{'width':80,'height':80,'fps':10}},p/'main.json')
            v=load_manifest(p/'main.json'); self.assertEqual(preflight(v)['graph_frames_checked'],10)
            save_manifest({'schema_version':1,'includes':['main.json']},p/'child.json')
            with self.assertRaises(ManifestError): load_manifest(p/'main.json')

    def test_preflight_catches_late_invalid_track(self):
        from motionkit2d import compile_episode, preflight, ManifestError
        v=compile_episode({'schema_version':1,'scenes':[{'seconds':1,'nodes':[{'id':'x','opacity':{'keys':[{'time':0,'value':1},{'time':.5,'value':2}]}}]}]})
        with self.assertRaises(ManifestError): preflight(v)


class QualityRunnerTests(unittest.TestCase):
    def test_black_frames_fail_and_missing_graph_is_incomplete(self):
        from motionkit2d import Scene, Video, quality_report
        video=Video([Scene('black',.2,lambda im,f:None)],width=40,height=40,fps=10,background='#000000')
        report=quality_report(video)
        self.assertEqual(report['status'],'FAIL')
        self.assertEqual(report['frames_checked'],2)
        self.assertEqual(report['coverage']['layout'],'NOT TESTED')
        video.background='#808080'
        self.assertEqual(quality_report(video)['status'],'INCOMPLETE')

    def test_decoded_report_matches_frame_count(self):
        import tempfile
        from pathlib import Path
        from motionkit2d import Scene, Video, SceneGraph, quality_report, render
        video=Video([Scene('empty graph',.2,SceneGraph())],width=40,height=40,fps=10,background='#808080')
        with tempfile.TemporaryDirectory() as folder:
            path=render(video,Path(folder)/'qc.mp4',backend='cpu',encoder='cpu')
            report=quality_report(video,decoded_path=path)
            self.assertEqual(report['status'],'PASS')
            self.assertEqual(report['frames_checked'],2)


class StableContractTests(unittest.TestCase):
    def test_public_legacy_and_new_exports(self):
        import motionkit2d as mk
        for name in ('Video','Scene','Transform','stand','walk','reach','sit','Prop','Attachment',
                     'Camera2D','SceneGraph','AnimatedText','mix_audio','preflight','quality_report','Emitter'):
            self.assertIn(name,mk.__all__)
            self.assertTrue(callable(getattr(mk,name)))

    def test_missing_schema_and_nonfinite_geometry_are_rejected(self):
        import tempfile
        from pathlib import Path
        from motionkit2d import load_manifest, save_manifest, ManifestError, Ballistic
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'manifest.json'
            save_manifest({'scenes':[{'seconds':1}]},path)
            with self.assertRaises(ManifestError): load_manifest(path)
        with self.assertRaises(ValueError): Rect(0,0,float('inf'),3)
        with self.assertRaises(ValueError): Ballistic().bounce(1,floor_y=10,step=float('nan'))
