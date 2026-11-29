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
