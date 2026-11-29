from classroom import make_classroom
from pathlib import Path

VIDEO=make_classroom(audio_path=Path(__file__).with_name('release.wav'))
