from motionkit2d import Appearance
from classroom import make_classroom
from pathlib import Path

VIDEO=make_classroom(540,960,audio_path=Path(__file__).with_name('release.wav'),appearance=Appearance(
    shirt='#BE6E73',trousers='#3D425B',hair='#593D35',hairstyle='long',head=.95))
