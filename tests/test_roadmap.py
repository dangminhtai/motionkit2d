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
