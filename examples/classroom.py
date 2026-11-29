"""Shared choreography for landscape and portrait acceptance films."""
from motionkit2d import (
    Appearance, Attachment, AudioCue, Character, Cues, Layout, Prop, Scene,
    Transform, Video, catalog, draw, frame_strip, pose_transition, reach, sit,
    stand, text_block, tween, walk,
)


CAPTION='Bước vào lớp, đặt balô xuống ghế.\nSẵn sàng cho một ngày học mới.'


def make_classroom(width=960,height=540,*,appearance=None,cues=None,audio_path=None):
    appearance=appearance or Appearance()
    cues=cues or Cues(arrive=2.4,release=3.5,leave=4.4,sit=6.5,end=8.2)
    if not 0<cues['arrive']<cues.at('release',-.4)<cues['release']<cues['leave']<cues.at('sit',-.7)<cues['sit']<cues['end']:
        raise ValueError('Classroom cues must leave time for each action')
    layout=Layout(width,height)
    portrait=height>width
    unit=min(width/620,height/430)
    floor=height*(.78 if portrait else .84)
    chair_x=width*(.48 if portrait else .51)
    chair2_x=chair_x+unit*112
    chair1=Prop(catalog.get('school.chair'),transform=Transform(chair_x-42*unit,floor-146*unit,unit))
    chair2=Prop(catalog.get('school.chair'),transform=Transform(chair2_x-42*unit,floor-146*unit,unit))
    seat=chair1.anchor('seat',0)
    stop=chair_x-50*unit
    final=chair2_x-12*unit
    start=layout.safe.x+28*unit
    bag_scale=.65
    # Target handle height places the bag bottom exactly on the seat surface.
    put=(50,(seat[1]-floor)/unit-67*bag_scale)
    grip=(40,-148*appearance.torso)
    standing=stand(appearance)
    holding=reach(standing,grip)
    placing=reach(standing,put)
    seated=sit(appearance)

    def pose(t):
        if t<cues['arrive']:
            stepping=reach(walk(t,appearance),grip)
            return pose_transition(t,cues.at('arrive',-.4),cues['arrive'],stepping,holding)
        if t<=cues['release']:
            return pose_transition(t,cues.at('arrive',.35),cues['release'],holding,placing)
        if t<cues['leave']:
            return pose_transition(t,cues['release'],cues.at('release',.6),placing,standing)
        if t<cues.at('sit',-.7):
            moving=walk(t-cues['leave'],appearance)
            blend=tween(t,cues['leave'],cues.at('leave',.3))*(1-tween(t,cues.at('sit',-1),cues.at('sit',-.7)))
            return standing.blend(moving,blend)
        return pose_transition(t,cues.at('sit',-.7),cues['sit'],standing,seated)

    def position(t):
        x=tween(t,0,cues['arrive'],start,stop,ease='linear')
        if t>=cues['leave']:
            x=tween(t,cues['leave'],cues.at('sit',-.7),stop,final,ease='linear')
        return Transform(x,floor,unit)

    actor=Character(appearance,pose=pose,transform=position)
    bag=Attachment(Prop(catalog.get('school.backpack'),transform=Transform(scale=bag_scale)),
                   'handle',actor,'hand_right',release=cues['release'])
    # Backpack after release is behind the student as they cross to the next chair.
    board_width=width*(.72 if portrait else .32)
    board_x=width*.5-board_width/2 if portrait else layout.safe.x+8
    board=Prop(catalog.get('school.board'),transform=Transform(board_x,
        height*(.29 if portrait else .34),board_width/360))
    title=text_block('VÀO LỚP',layout.safe.width,height*.10,size=round(min(width*.07,44)))
    caption_width=layout.safe.width if portrait else width*.56
    caption=text_block(CAPTION,caption_width,height*.14,size=round(min(width*.04,24)),min_size=12)
    caption_x=layout.safe.x if portrait else width*.38
    caption_y=height*.075+title.height+layout.safe.y if portrait else layout.safe.y+5

    def paint(im,f):
        d=draw.draw(im)
        im.paste('#EFE9DC',(0,0,*im.size))
        draw.rect(d,0,floor+2,width,height-floor,0,'#D4C5AC')
        draw.line(d,[(0,floor+2),(width,floor+2)],'#A69982',2)
        board.draw(im,f.t)
        chair1.draw(im,f.t)
        chair2.draw(im,f.t)
        bag.draw(im,f.t)
        actor.draw(im,f.t)
        # Handle is above the bag; redraw the small hand to show the grip.
        if f.t<cues['release']:
            hand=actor.anchor('hand_right',f.t)
            draw.oval(d,*hand,4*unit,4*unit,appearance.skin)
        title.draw(im,layout.safe.x,layout.safe.y,color='#254A47')
        caption.draw(im,caption_x,caption_y,color='#5A655D')
        phase=('Đang bước vào' if f.t<cues['arrive'] else
               'Đặt balô' if f.t<cues['release'] else
               'Buông tay' if f.t<cues['leave'] else
               'Đến ghế bên cạnh' if f.t<cues['sit'] else 'Sẵn sàng học')
        draw.text(im,width/2,height*.92,phase,round(min(width*.034,21)),style='sans',c='#42564F')

    audio=(AudioCue(audio_path,cues['release'],.55),) if audio_path else ()
    video=Video([Scene('Vào lớp · đặt balô · ngồi xuống',cues['end'],paint,still=cues['release'])],
                width=width,height=height,fps=24,audio=audio)
    # Expose scene objects to inspection/tests without mutating animation state.
    video.classroom=dict(actor=actor,bag=bag,chairs=(chair1,chair2),cues=cues,
                         layout=layout,title=title,caption=caption,unit=unit,
                         caption_origin=(caption_x,caption_y),board=board)
    return video


def write_inspection(video,prefix):
    release=round(video.classroom['cues']['release']*video.fps)
    frame_strip(video,range(release-5,release+7),str(prefix)+'_release_strip.png',columns=4,tile_width=320)
    frame_strip(video,[0,24,57,release-1,release,release+12,120,144,174,195],
                str(prefix)+'_storyboard.png',columns=5,tile_width=280)
