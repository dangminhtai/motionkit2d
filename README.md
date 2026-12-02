# MotionKit2D

Python tools for procedural 2D animation: characters, scene graphs, cameras,
anchored props, browser preview, timed text, audio mixing, H.264 and alpha export.

[Repository](https://github.com/dangminhtai/motionkit2d) |
[Documentation](https://github.com/dangminhtai/motionkit2d/blob/main/docs/index.md) |
[Verification evidence](https://github.com/dangminhtai/motionkit2d/blob/main/docs/verification.md) |
[Issues](https://github.com/dangminhtai/motionkit2d/issues)

## Install

Requires Python 3.10+. Install FFmpeg and ffprobe separately and add them to PATH
for video export, audio processing and media verification.

```shell
python -m pip install motionkit2d
# Optional OpenGL, font glyph checks and offline speech alignment:
python -m pip install "motionkit2d[gpu,quality,speech]"
```

## Run an animation

Save as `demo.py`:

```python
from motionkit2d import Character, Scene, SceneGraph, Node, Transform, Video

actor = Character(transform=Transform(160, 160, .6))
actor.perform(body="walk", arms="wave", face="happy")
graph = SceneGraph([Node("actor", actor)])
VIDEO = Video([Scene("Hello", 2, graph)], width=320, height=180, fps=24)
```

```shell
python -m motionkit2d demo.py --frame 12 --output preview.png
python -m motionkit2d demo.py --backend cpu --encoder cpu --output demo.mp4
python -m motionkit2d demo.py --verify --output demo.mp4
```

## Current API

| Area | Entry points |
|---|---|
| Characters | CharacterBuilder, Face, Action, Character.perform |
| Scenes and cameras | Node, SceneGraph, Camera2D; separate world/HUD roots |
| Props | Asset, Registry, Prop, Attachment and named anchors |
| Interactions | Choreography with contact-checked pick-up, hand-off and release |
| Spatial layout | Rect, SafeZone, fit, arrange, find_path, MotionPath |
| Animation | Track, Emitter, morph_polygon, Ballistic, spring |
| Typography | AnimatedText, WordTiming, reviewed JSON timestamps, optional Whisper adapter |
| Audio | AudioCue, mix_audio, BeatTrack, loudness, normalize_audio |
| Data | JSON manifests, includes, preset files, preflight |
| Quality checks | Full decode, bounds, reading time, clipping, pixel heuristics |
| Preview | `python -m motionkit2d project.py --preview` on loopback |
| Output | MP4/H.264, RGBA PNG sequence, WebM VP9 alpha |

## Limits

- Characters and social/object actions are procedural gestures. Choreography
  checks hand/prop contact and continuity; the caller positions actors. There
  is no acting planner.
- Polygon morph requires corresponding vertices. Physics includes ballistics,
  ground bounce and springs, not a general rigid-body solver.
- Attachment freezes on release; Choreography offers deterministic ballistic release.
- Native GPU drawing supports `gpu_paint` and opt-in SceneGraph built-in drawables.
  Arbitrary Pillow callbacks, clips and effects still raster on CPU before upload.
- Whisper word timestamps require an optional local model and are predictions,
  not guaranteed forced alignment. Beat/BPM detection is an onset heuristic.
- WebM VP9 alpha needs FFmpeg with libvpx and currently has no audio mixing.
- QC may flag intentional cuts/black frames. PASS covers implemented technical
  checks and does not certify artistic quality or flash safety.

## Documentation and verification

The [API guide](https://github.com/dangminhtai/motionkit2d/blob/main/docs/guide.md)
describes the current API. Versioned historical reports are separate from it.
[Verification records](https://github.com/dangminhtai/motionkit2d/tree/main/verification)
contain one current test log, acceptance report and benchmark, with scope and
limitations. These are local test evidence, not CI attestations. Prior records
remain in Git history rather than parallel files in the working tree.

The source distribution includes docs/, verification/, examples/ and tests/.
The installed wheel contains the runtime library and bundled fonts.
See [publishing/provenance](https://github.com/dangminhtai/motionkit2d/blob/main/docs/publishing.md)
for the distinction between file hashes and publisher identity attestations.

## Develop from source

```shell
python -m pip install -e ".[gpu,quality]"
python -m unittest discover -s tests -v
python -m motionkit2d examples/episode.json --validate
python -m motionkit2d examples/animation.py --quality
```

The examples/ and tests/ commands require the repository or source distribution.
--quality exits with 0 for PASS, 1 for FAIL, and 2 for INCOMPLETE.
