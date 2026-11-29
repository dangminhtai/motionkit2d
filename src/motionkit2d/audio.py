"""Audio sources positioned in seconds on the output video timeline."""
from dataclasses import dataclass
from math import isfinite
from pathlib import Path


@dataclass(frozen=True)
class AudioCue:
    path: str | Path
    start: float = 0
    volume: float = 1

    def __post_init__(self):
        if any(not isfinite(v) or v<0 for v in (self.start,self.volume)):
            raise ValueError('Audio start and volume must be finite and nonnegative')
