"""Real character/prop hand-off, contact and stateless ballistic release."""
import unittest
from pathlib import Path
import runpy

from motionkit2d import Asset, Character, Choreography, Node, Prop, SceneGraph, Transform, draw
from motionkit2d.scene_graph import inverse_point


class InteractionTests(unittest.TestCase):
    def test_demo_contact_at_every_held_frame(self):
        video=runpy.run_path(str(Path(__file__).resolve().parents[1]/'examples/interactions.py'))['VIDEO']
        for scene in video.scenes:
            graph=scene.paint
            props=[node.content for node in graph.nodes.values()
                   if isinstance(node.content,Choreography)]
            self.assertEqual(len(props),1)
            movement=props[0]
            for index in range(round(scene.seconds*video.fps)):
                t=index/video.fps
                if scene.name=='pick and release':
                    owner=graph.nodes['actor'].content if .5<=t<1.5 else None
                    hand='hand_right'
                elif scene.name=='hand over':
                    owner=graph.nodes['first' if t<1 else 'second'].content
                    hand='hand_right' if t<1 else 'hand_left'
                else:
                    owner=graph.nodes['actor'].content if t<1.5 else None
                    hand='hand_right'
                if owner is not None:
                    distance=sum((a-b)**2 for a,b in zip(movement.anchor('grip',t),
                                                          owner.anchor(hand,t)))**.5
                    self.assertLessEqual(distance,1,scene.name)

    def test_parent_scale_rotation_flip_preserve_contact_through_handoff(self):
        actor=Character(transform=Transform(20,250))
        parent=lambda t:Transform(100+20*t,30,1.6+.1*t,30+10*t,True)
        graph=SceneGraph([Node('parent',transform=parent),Node('actor',actor,parent='parent')])
        target=graph.bind('actor')
        asset=Asset('test.dot',(10,10),{'grip':(5,5)},lambda image:None)
        hx,hy=target.anchor('hand_right',0)
        basis=Transform(scale=.8,rotation=-15)
        dx,dy=basis.vector((5,5))
        original=Transform(hx-dx,hy-dy,.8,-15)
        sequence=Choreography(Prop(asset,transform=original)).pick_up(target,at=0)
        self.assertEqual(sequence.world_transform(0),original)
        for t in (0,.25,.5,.75,1):
            self.assertLess(sum((a-b)**2 for a,b in zip(sequence.anchor('grip',t),
                                                        target.anchor('hand_right',t))),1e-10)
        second=Character()
        other_parent=Transform(350,10,.7,-25)
        local=inverse_point(other_parent,sequence.anchor('grip',1))
        hand=second.local_anchor('hand_right',1)
        second.transform=Transform(local[0]-hand[0],local[1]-hand[1])
        other=SceneGraph([Node('parent',transform=other_parent),
                          Node('actor',second,parent='parent')]).bind('actor')
        before=sequence.world_transform(1)
        sequence.hand_over(other,at=1)
        after=sequence.world_transform(1)
        for key in ('x','y','scale','rotation'):
            self.assertAlmostEqual(getattr(after,key),getattr(before,key),places=9)
        self.assertEqual(after.flip,before.flip)
        for t in (1,1.25,1.5):
            self.assertLess(sum((a-b)**2 for a,b in zip(sequence.anchor('grip',t),
                                                        other.anchor('hand_right',t))),1e-10)

    def test_release_inherits_moving_parent_world_velocity(self):
        actor=Character(transform=Transform(20,250))
        graph=SceneGraph([Node('parent',transform=lambda t:Transform(100+10*t,0)),
                          Node('actor',actor,parent='parent')])
        target=graph.bind('actor')
        asset=Asset('test.dot',(10,10),{'grip':(5,5)},lambda image:None)
        x,y=target.anchor('hand_right',0)
        prop=Prop(asset,transform=Transform(x-5,y-5))
        movement=Choreography(prop).pick_up(target,at=0).release(at=1,gravity=(0,0))
        at=movement.world_transform(1)
        later=movement.world_transform(1.5)
        self.assertAlmostEqual(later.x-at.x,5,places=2)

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
