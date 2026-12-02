# Verification

The repository keeps one current set of evidence:

- [Test log](../verification/tests.txt): installed-library unittest results.
- [Baseline log](../verification/baseline.txt): 1.0.2 wheel tests, environment
  and the original clipping reproduction.
- [Acceptance report](../verification/report.json): package version, test count,
  preflight, full media decode, QC findings and evidence checksums.
- [Benchmark](../verification/benchmark.json): 320×180 before/after graph data,
  720p/1080p render-only timings, decoded exports, observed peak RSS on the
  60-second export and the recorded environment. The peak was sampled every
  10 ms with psutil 6.0.0; it is a sampled maximum, not an exact OS high-water mark.
- [Vietnamese speech sample](../verification/speech_vi.mp3) and
  [word boundaries](../verification/speech_vi.json): `vi-VN-HoaiMyNeural` speech
  generated with edge-tts 7.4.2. The provider marks `Xin` at 0.125–0.375s,
  `chào` at 0.375–0.6125s and `bạn` at 0.6125–0.9625s. The transcript, ordered
  intervals, decoded duration (1.872s) and voiced interval (about 0.225–0.965s)
  were checked. These marks are provider metadata, not manually audited
  acoustic boundaries.

Regenerate with the installed package, without PYTHONPATH=src:

```shell
python tools/acceptance.py
python tools/benchmark.py --mode matrix --output output/benchmark.json
# Optional longer classroom/media checks:
python tools/acceptance.py --extended
# Optional complete backend/encoder comparisons:
python tools/benchmark.py --mode export
```

For an optional browser check, install Playwright and its Chromium browser,
then run `python tools/preview_browser_smoke.py`. This checks play, seek,
scene selection, overlays, syntax-error recovery and shutdown. It ran on
Windows 11 with Chromium 140; CI runs the loopback HTTP test on all supported
OS jobs but does not install a browser. The [release-candidate CI run](https://github.com/dangminhtai/motionkit2d/actions/runs/46909933711)
passed the build and all six Windows/Ubuntu/macOS × Python 3.10/3.12 jobs.

The default acceptance runs the full unittest suite, renders the animation demo,
checks full decode and QC, and validates the JSON example. It also exports
`examples/integrated.py` and compares its preview frame to the frame renderer.
The extended mode
also renders the classroom demos and checks the release sound waveform.
Reports are written to output/ by default. Reviewed results replace the files in
verification/; old results remain in Git history, not numbered directories.

Test source hashes use UTF-8/LF text so that Windows and Linux checkouts agree.
Evidence file hashes cover the exact bytes of tests.txt and benchmark.json.
The baseline log has its own checksum in the report.

These local records are not CI attestations or proof of artistic quality. See
[publishing](publishing.md) for publisher identity and the public CI workflow.
GPU results apply only to the hardware recorded in the report. Browser GUI
playback and all project-specific presets are not covered.
The matrix includes a same-machine 1.0.2 wheel baseline for 10-node 720p/1080p
and text. The 320×180 graph comparison covers 10/100/1,000 nodes with equal
frame hashes; it omits old-version 100/1,000-node high-resolution baselines because
those runs are much heavier. GPU-native graph and browser preview were checked
on Windows/Intel; VP9/Opus sample tests also run on Windows, Ubuntu and macOS
in CI. These samples do not cover every driver or encoder build. Whisper's
English `base.en` audio smoke test passed. On the Vietnamese sample, `medium`
recognized all three words with intervals 0–0.50s, 0.50–0.70s and 0.70–0.96s;
`base` rejected the transcript mismatch. This is a real adapter check on one
short sample, not a general Vietnamese alignment-quality claim.
