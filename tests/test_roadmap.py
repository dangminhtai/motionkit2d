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
