"""Tools for writing, animating, rendering and validating 2D scenes in Python."""
from . import assets, draw, effects, presets
from .effects import Key, Track, tween
from .export import render, save_frame, storyboard, verify, frame_strip
from .timeline import Frame, Scene, Transition, Video, layers
from .rig import Transform, Appearance, Pose, Character, Prop, Attachment, stand, walk, reach, sit, pose_transition
from .catalog import Asset, Registry, catalog
from .cues import Cues
from .audio import AudioCue
from .layout import Layout, Rect, TextBlock, text_block
from .gpu import GPUCanvas, GPUUnavailable, gpu_info

__version__ = '0.3.0'

__all__ = [
    'Frame','Key','Scene','Track','Transition','Video','assets','draw','effects',
    'layers','presets','render','save_frame','storyboard','tween','verify',
    'Transform','Appearance','Pose','Character','Prop','Attachment','stand','walk',
    'reach','sit','pose_transition','Asset','Registry','catalog','Cues','AudioCue',
    'Layout','Rect','TextBlock','text_block','frame_strip',
    'GPUCanvas','GPUUnavailable','gpu_info',
]
