# Verification

The repository keeps one current set of evidence:

- [Test log](../verification/tests.txt): installed-library unittest results.
- [Acceptance report](../verification/report.json): package version, test count,
  preflight, full media decode, QC findings and evidence checksums.
- [Benchmark](../verification/benchmark.json): 720p/1080p render-only timings,
  separate decoded exports and the environment in which they were recorded.

Regenerate with the installed package, without PYTHONPATH=src:

```shell
python tools/acceptance.py
python tools/benchmark.py --mode matrix --output output/benchmark.json
# Optional longer classroom/media checks:
python tools/acceptance.py --extended
# Optional complete backend/encoder comparisons:
python tools/benchmark.py --mode export
```

The default acceptance runs the full unittest suite, renders the animation demo,
checks full decode and QC, and validates the JSON example. The extended mode
also renders the classroom demos and checks the release sound waveform.
Reports are written to output/ by default. Reviewed results replace the files in
verification/; old results remain in Git history, not numbered directories.

Test source hashes use UTF-8/LF text so that Windows and Linux checkouts agree.
Evidence file hashes cover the exact bytes of tests.txt and benchmark.json.

These local records are not CI attestations or proof of artistic quality. See
[publishing](publishing.md) for publisher identity and the public CI workflow.
GPU results apply only to the hardware recorded in the report. Real TTS-provider
speech, GUI playback and all project-specific presets are not covered.
The matrix includes a same-machine 1.0.2 wheel baseline for 10-node 720p/1080p
and text; it omits old-version 100/1,000-node high-resolution baselines because
those runs are much heavier. Current preview,
GPU-native graph and alpha-codec results are Windows/Intel/FFmpeg checks; they
are not a cross-platform guarantee. Whisper's English audio smoke test is an
adapter check, not Vietnamese alignment-quality validation.
