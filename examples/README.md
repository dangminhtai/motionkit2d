# Examples

Run from the repository root after installing the package.

```shell
python -m motionkit2d examples/animation.py --backend cpu --encoder cpu
python -m motionkit2d examples/director.py --storyboard
python -m motionkit2d examples/episode.json --validate
```

The classroom demos (`vao_lop.py`, `vao_lop_doc.py`) use a generated WAV fixture.
Create it before rendering these examples:

```shell
python examples/make_demo_audio.py
python -m motionkit2d examples/vao_lop.py --backend cpu --encoder cpu
```

The generated `release.wav` is ignored by Git. Tests generate their own audio
fixtures and do not require this file. Render outputs belong in `output/`.
