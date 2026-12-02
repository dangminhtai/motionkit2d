"""Tools for writing, animating, rendering and validating 2D scenes in Python."""
from . import assets, draw, effects, presets
from .effects import Key, Track, tween
from .export import render, render_alpha, save_frame, save_png_sequence, storyboard, verify, verify_alpha, frame_strip
from .timeline import Frame, Scene, Transition, Video, layers
from .rig import Transform, Appearance, Pose, Character, Prop, Attachment, stand, walk, reach, sit, pose_transition
from .catalog import Asset, Registry, catalog
from .cues import Cues
from .audio import AudioCue
from .layout import Layout, Rect, TextBlock, text_block
from .gpu import GPUCanvas, GPUUnavailable, gpu_info
from .characters import Face, expression_transition, CharacterBuilder, Action, Performance, action_names
from .scene_graph import Node, SceneGraph
from .camera import Camera2D
from .environments import Environment, Bedroom, Cafe, Study, Park, LivingRoom, Street
from .composition import SafeZone, fit, arrange, composition, overlaps
from .visual_effects import EffectRegistry, effects_registry, chain
from .transitions import register_transition, transition_names
from .typography import AnimatedText, Subtitle, WordTiming, WhisperWordAligner, load_word_timings, subtitle_timing, reading_time
from .audio_analysis import BeatMap, analyze_audio, analyze_samples
from .compiler import ManifestError, compile_episode, load_manifest
from .preset_library import PresetLibrary
from .constraints import MotionPath, find_path, align, contain, collisions
from .interactions import Choreography
from .dynamics import Ballistic, Emitter, spring, morph_polygon
from .mixer import mix_audio, loudness, normalize_audio, BeatTrack, SpeechSynthesizer
from .manifest import resolve_manifest, save_manifest, preflight
from .qc import quality_report, decoded_frames

__version__ = '1.1.0rc2'

__all__ = [
    'Frame','Key','Scene','Track','Transition','Video','assets','draw','effects',
    'layers','presets','render','render_alpha','save_frame','save_png_sequence','storyboard','tween','verify','verify_alpha',
    'Transform','Appearance','Pose','Character','Prop','Attachment','stand','walk',
    'reach','sit','pose_transition','Asset','Registry','catalog','Cues','AudioCue',
    'Layout','Rect','TextBlock','text_block','frame_strip',
    'GPUCanvas','GPUUnavailable','gpu_info',
    'Face','expression_transition','CharacterBuilder','Action','Performance','action_names',
    'Node','SceneGraph','Camera2D','Environment','Bedroom','Cafe','Study','Park','LivingRoom','Street',
    'SafeZone','fit','arrange','composition','overlaps','EffectRegistry','effects_registry','chain',
    'register_transition','transition_names','AnimatedText','Subtitle','WordTiming','WhisperWordAligner','load_word_timings','subtitle_timing','reading_time',
    'BeatMap','analyze_audio','analyze_samples','ManifestError','compile_episode','load_manifest',
    'PresetLibrary',
    'MotionPath','find_path','align','contain','collisions',
    'Choreography',
    'Ballistic','Emitter','spring','morph_polygon',
    'mix_audio','loudness','normalize_audio','BeatTrack','SpeechSynthesizer',
    'resolve_manifest','save_manifest','preflight',
    'quality_report','decoded_frames',
]
