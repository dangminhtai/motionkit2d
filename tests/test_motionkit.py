import unittest

from motionkit2d import Key, Scene, Track, Transition, Video, assets, draw, effects, tween, render
from PIL import Image, ImageChops


def fill(color):
    def paint(im,frame):
        im.paste(color,(0,0,*im.size))
    return paint


class MotionKitTests(unittest.TestCase):
    def test_rgba_crossfade_keeps_straight_color_at_half_alpha(self):
        video=Video([Scene('clear',1,fill((0,0,0,0))),
                     Scene('red',1,fill((255,0,0,255)),Transition('crossfade',.3))],
                    width=32,height=32,fps=10,background=(0,0,0,0),alpha=True)
        red,green,blue,alpha=video.frame(11).getpixel((16,16))
        self.assertEqual((red,green,blue),(255,0,0))
        self.assertTrue(127<=alpha<=128)

    def test_keyframes(self):
        track=Track(Key(0,(10,20),'linear'),Key(2,(30,60)),Key(3,(40,60)))
        self.assertEqual(track(-1),(10,20))
        self.assertEqual(track(1),(20,40))
        self.assertEqual(track(2),(30,60))
        self.assertEqual(track(9),(40,60))
        self.assertEqual(tween(.5,0,1,'#000000','#ffffff'),'#808080')
        self.assertEqual(tween(1,1,1,0,1),1)
        with self.assertRaises(ValueError):
            Track(Key(1,0),Key(1,1))

    def test_incoming_transition_does_not_extend_timeline(self):
        for kind in ['crossfade','dip','slide']:
            with self.subTest(kind=kind):
                film=Video((Scene('A',1,fill('#000000')),
                            Scene('B',1,fill('#ffffff'),Transition(kind,.5))),
                           width=40,height=60,fps=10)
                self.assertEqual(film.frame_count,20)
                self.assertEqual(film.frame(10).getpixel((20,30)),(0,0,0))
                self.assertEqual(film.frame(14).getpixel((20,30)),(255,255,255))
                self.assertNotEqual(film.frame(12).tobytes(),film.frame(14).tobytes())
        with self.assertRaises(ValueError):
            Video((Scene('premature',1,fill('#ffffff'),Transition()),))
        odd=Video((Scene('odd',1,fill('#ffffff')),),width=1001)
        self.assertEqual(odd.frame(0).size,(1001,576))
        with self.assertRaisesRegex(ValueError,'even dimensions'):
            render(odd,'output/odd.mp4')

    def test_native_portrait_and_random_access(self):
        def paint(im,frame):
            draw.stage(im,frame.t,theme='blue',floor=210,seed=83)
            draw.person(im,60,210,.36,color=draw.BLUE)
            draw.say(im,frame.t,.05,60,45,'Tử tế',23,style='bold',c=draw.GOLD,glow=True)
        film=Video((Scene('Dọc',1,paint),),width=120,height=240)
        first=film.frame(12)
        later=film.frame(23)
        self.assertIsNotNone(ImageChops.difference(first,later).getbbox())
        self.assertIsNone(ImageChops.difference(first,film.frame(12)).getbbox())
        self.assertEqual(first.size,(120,240))

    def test_assets_accept_new_content(self):
        im=Image.new('RGB',(500,400))
        assets.place_phone(im,assets.phone_chat(1,[assets.Message('Một lời nhắn '*35,.1)],
                                                name='Tên dài '*50),90,100,scale=.35)
        assets.place_phone(im,assets.phone_feed(author='Người mới',caption='Xin chào'),135,100,scale=.33)
        draw.eye(im,125,60,scale=.18,opening=.65,green=.4)
        left,right=assets.balance(im,125,185,scale=.32,tilt=-8)
        self.assertLess(left[0],right[0])
        self.assertGreater(left[1],right[1])
        self.assertIsNotNone(im.getbbox())

    def test_sprites_clip_and_keep_pivot(self):
        im=Image.new('RGB',(64,64))
        art=effects.layer(8,12)
        art.paste('#ffffff',(0,0,*art.size))
        effects.sprite(im,art,16,16,rotation=90,anchor=(0,0))
        bounds=im.getbbox()
        self.assertEqual(bounds,(32,16,56,32))
        effects.sprite(im,art,-2,1)
        self.assertEqual(im.getpixel((0,0)),(255,255,255))


if __name__=='__main__':
    unittest.main()
