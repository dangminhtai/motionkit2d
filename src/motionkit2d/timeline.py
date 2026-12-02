"""Frame-accurate scene sequencing for deterministic 2D animation."""
from bisect import bisect_right
from collections.abc import Callable
from dataclasses import dataclass
from math import isfinite

from PIL import Image

from .draw import S
from .effects import curve


def _blend(previous,current,amount):
    if previous.mode=='RGBA' and current.mode=='RGBA':
        return Image.blend(previous.convert('RGBa'),current.convert('RGBa'),amount).convert('RGBA')
    return Image.blend(previous,current,amount)


@dataclass(frozen=True)
class Frame:
    index: int
    local_index: int
    scene_frames: int
    fps: int
    width: int
    height: int

    @property
    def t(self):
        """Seconds elapsed in this scene."""
        return self.local_index/self.fps

    @property
    def time(self):
        """Seconds elapsed in the whole video."""
        return self.index/self.fps

    @property
    def progress(self):
        return self.local_index/max(1,self.scene_frames-1)


@dataclass(frozen=True)
class Transition:
    kind: str = 'crossfade'
    seconds: float = .35
    ease: str = 'smooth'
    color: str = '#000000'
    mode: str = 'freeze'

    def __post_init__(self):
        from .transitions import transition_names
        if self.mode not in {'freeze','overlap'}:
            raise ValueError('Transition mode must be freeze or overlap')
        if self.kind not in transition_names():
            raise ValueError(f'Unknown transition: {self.kind}')
        if not isfinite(self.seconds) or self.seconds<=0:
            raise ValueError('Transition seconds must be positive and finite')
        curve(0,self.ease)

    def combine(self,previous,current,p):
        amount=curve(p,self.ease)
        amount=max(0,min(1,amount))
        if self.kind not in {'crossfade','dip','slide'}:
            from .transitions import combine
            return combine(self.kind,previous,current,amount)
        if self.kind=='crossfade':
            return _blend(previous,current,amount)
        if self.kind=='dip':
            solid=Image.new(previous.mode,previous.size,self.color)
            if amount<.5:
                return _blend(previous,solid,2*amount)
            return _blend(solid,current,2*amount-1)
        shift=round(previous.width*amount)
        result=Image.new(previous.mode,previous.size)
        result.paste(previous,(-shift,0))
        result.paste(current,(previous.width-shift,0))
        return result


Painter=Callable[[Image.Image,Frame],None]


@dataclass(frozen=True)
class Scene:
    name: str
    seconds: float
    paint: Painter
    transition: Transition | None = None
    still: float | None = None
    gpu_paint: Painter | None = None


class Video:
    """An ordered list of scene callbacks. Dimensions are design pixels."""

    def __init__(self, scenes, *, width=1024, height=576, fps=30, background='#07090B', audio=(), alpha=False):
        if any(type(value) is not int or value<=0 for value in (width,height,fps)):
            raise ValueError('Video dimensions and FPS must be positive integers')
        self.scenes=tuple(scenes)
        self.width,self.height,self.fps=width,height,fps
        self.background=background
        self.alpha=bool(alpha)
        self.audio=tuple(audio)
        if not self.scenes:
            raise ValueError('A video needs at least one scene')

        starts=[]
        lengths=[]
        transitions=[]
        cursor=0
        for i,scene in enumerate(self.scenes):
            if not isfinite(scene.seconds) or scene.seconds<=0:
                raise ValueError(f'{scene.name}: duration must be positive and finite')
            length=round(scene.seconds*fps)
            if length<1:
                raise ValueError(f'{scene.name}: duration rounds to zero frames')
            overlap=round(scene.transition.seconds*fps) if scene.transition else 0
            if scene.transition and (i==0 or not 2<=overlap<=length):
                raise ValueError(f'{scene.name}: transition needs a previous scene and 2–{length} frames')
            if scene.transition and scene.transition.mode=='overlap':
                # Keep overlap regions disjoint: at most two simultaneous scenes.
                available=lengths[-1]-(transitions[-1] if i>1 else 0)
                if overlap>available:
                    raise ValueError('Overlapping transitions must fit the previous scene without triple overlap')
                cursor-=overlap
            if scene.still is not None and not 0<=scene.still<length/fps:
                raise ValueError(f'{scene.name}: still time is outside the scene')
            starts.append(cursor)
            lengths.append(length)
            transitions.append(overlap)
            cursor+=length
        self.starts=tuple(starts)
        self.lengths=tuple(lengths)
        self.transitions=tuple(transitions)
        self.frame_count=cursor

    @property
    def seconds(self):
        return self.frame_count/self.fps

    def _paint(self,slot,offset):
        image=Image.new('RGBA' if self.alpha else 'RGB',(self.width*S,self.height*S),self.background)
        state=Frame(self.starts[slot]+offset,offset,self.lengths[slot],
                    self.fps,self.width,self.height)
        self.scenes[slot].paint(image,state)
        return image

    def _frame_image(self,index):
        """Full supersampled Pillow frame, used by legacy parallel workers."""
        if type(index) is not int or not 0<=index<self.frame_count:
            raise ValueError(f'Frame index must be an integer from 0 to {self.frame_count-1}')
        slot=bisect_right(self.starts,index)-1
        offset=index-self.starts[slot]
        current=self._paint(slot,offset)
        overlap=self.transitions[slot]
        if offset<overlap:
            moving=self.scenes[slot].transition.mode=='overlap'
            previous_offset=self.lengths[slot-1]-overlap+offset if moving else self.lengths[slot-1]-1
            previous=self._paint(slot-1,previous_offset)
            current=self.scenes[slot].transition.combine(previous,current,offset/(overlap-1))
        return current

    def frame(self,index,*,backend='cpu'):
        if type(index) is not int or not 0<=index<self.frame_count:
            raise ValueError(f'Frame index must be an integer from 0 to {self.frame_count-1}')
        if backend in ('cpu','auto'):
            return self._frame_image(index).resize((self.width,self.height),Image.Resampling.LANCZOS)
        if backend!='gpu': raise ValueError('backend must be cpu, auto or gpu')
        if self.alpha: raise ValueError('GPU frame readback does not preserve alpha')
        from .gpu import GPUFrames
        with GPUFrames(self) as gpu:
            return Image.frombytes('RGB',(self.width,self.height),gpu.frame(index))

    def stills(self):
        """Return a representative frame index and caption for each scene."""
        for scene,start,length,overlap in zip(self.scenes,self.starts,self.lengths,self.transitions):
            k=max(overlap,length//2) if scene.still is None else round(scene.still*self.fps)
            yield start+min(k,length-1),scene.name


def layers(*painters):
    """Compose scene painters from back to front."""
    def composite(image,frame):
        for paint in painters:
            paint(image,frame)
    return composite
