"""Real character/prop hand-off, contact and stateless ballistic release."""
import unittest

from motionkit2d import Asset, Character, Choreography, Prop, Transform, draw


class InteractionTests(unittest.TestCase):
    def make_sequence(self):
        first=Character(transform=lambda t:Transform(100+20*t,250))
        second=Character(transform=lambda t:Transform(120+30*(t-1),250))
        asset=Asset('test.dot',(10,10),{'grip':(5,5)},
                    lambda image:draw.rect(draw.draw(image),0,0,10,10,0,'#FFFFFF'))
        hx,hy=first.anchor('hand_right',0)
        prop=Prop(asset,transform=Transform(hx-5,hy-5))
        sequence=Choreography(prop).pick_up(first,at=0).hand_over(second,at=1)
        return sequence

    def test_handoff_and_release_are_continuous_and_order_independent(self):
        sequence=self.make_sequence()
        at_handoff=sequence.world_transform(1)
        self.assertAlmostEqual(at_handoff.x,sequence.world_transform(1-1e-6).x,places=3)
        sequence.release(at=2,gravity=(0,100))
        release=sequence.world_transform(2)
        future=sequence.world_transform(2.5)
        self.assertAlmostEqual(future.x-release.x,15,places=2)
        self.assertAlmostEqual(future.y-release.y,12.5,places=2)
        samples={t:sequence.world_transform(t) for t in (0,.5,1,1.5,2,2.5)}
        for t in reversed(samples): self.assertEqual(sequence.world_transform(t),samples[t])

    def test_rejects_handoff_without_contact(self):
        sequence=self.make_sequence()
        distant=Character(transform=Transform(800,250))
        with self.assertRaisesRegex(ValueError,'continuously'):
            sequence.hand_over(distant,at=1.5)
