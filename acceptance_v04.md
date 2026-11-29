# Nghiệm thu MotionKit2D 0.4.0 — 2026-11-30

Trạng thái: **implementation + regression PASS; demo preview đã render**.
Đây không phải nghiệm thu một tập phim hoặc toàn bộ roadmap v1.0.

## Môi trường và khả năng tái lập

- Windows, Python 3.12.4, FFmpeg/ffprobe trong PATH.
- Môi trường riêng `.venv-v04`, package cài từ wheel
  `dist/motionkit2d-0.4.0-py3-none-any.whl`, không import từ `src`.
- `motionkit2d.__version__` và installed distribution metadata đều là 0.4.0.
- So SHA-256 của 31 file Python source với package đã cài: không khác biệt.
- GPU thực: Intel Iris Xe, OpenGL 3.3.0 (driver 31.0.101.5081), ModernGL 5.13.0.
- Source baseline trước thay đổi: 20 test thành công, GPU group skip trên Python
  hệ thống thiếu ModernGL. Sau khi dùng môi trường có GPU, suite mở rộng chạy đủ.

Lệnh nghiệm thu:

```powershell
python -m build --wheel --no-isolation
python -m venv --system-site-packages .venv-v04
.\.venv-v04\Scripts\python.exe -m pip install --no-deps .\dist\motionkit2d-0.4.0-py3-none-any.whl
.\.venv-v04\Scripts\python.exe -m pip install "moderngl>=5.12,<6" "fonttools>=4,<5"
.\.venv-v04\Scripts\python.exe tools\acceptance_v04.py
```

## Kết quả thực tế

| Kiểm tra | Expected / actual | Status | Evidence |
|---|---|---|---|
| Regression wheel | 50 test thành công; actual: 50/50, không skip, 25.619s | PASS | `output/tests_v04_installed.txt` |
| API cũ | Rig, cues, attachment, transition clocks, audio waveform, Windows ACL, worker ordering, GPU pixels tiếp tục đúng | PASS | Test v0.1/v0.2/v0.3 trong cùng log |
| API mới | Builder/Face/actions, parent/flip/inverse transform, HUD độc lập camera, opacity/clip/z-order, Unicode text, external catalog, manifest invalid input, nested attachment | PASS | `tests/test_director.py` và installed log |
| Audio | Duck giảm RMS, fade biên, looping/envelope; voice chồng chỉ duck một lần; stereo clipping không bị downmix triệt tiêu | PASS | FFmpeg encode/decode + waveform assertions trong tests |
| Beat heuristic | Click tổng hợp cách .5s → BPM gần 120; silence → không beat/BPM | PASS | SignalTests; không phải benchmark trên nhạc thực |
| GPU mới | Iris dùng CPU compositor rồi GPU upload; khác pixel so CPU <=3 | PASS | GPUCompatibilityTests trên Iris Xe |
| JSON demo | H.264/yuv420p, 640×360, 24fps, 132 frame, 5.5s, 0 audio; full decode OK | PASS | `output/episode_v04.mp4`, `output/acceptance_v04.json` |
| Python demo | Cùng format, 72 frame, 3s, full decode OK | PASS | `output/director_v04.mp4`, JSON report |
| Visual review tĩnh | Đã mở hai storyboard, strip 60–71, frame chuyển cảnh 71 và ảnh frame 36 decode từ MP4 | PASS trong phạm vi ảnh đã xem | PNG trong `output/` |
| Playback GUI/chất lượng toàn chuyển động/nghe audio | Chưa xem bằng player hoặc nghe bằng thiết bị âm thanh | NOT TESTED | Không suy diễn từ decode hoặc storyboard |
| 41 preset NEON | Đã đọc 5 catalog; chưa biên dịch/render toàn bộ bằng project adapter | NOT TESTED | `UPGRADE.md` mô tả schema khác biệt |
| LUFS/TTS/morph/physics | Chưa triển khai | N/A cho release này | Roadmap trong UPGRADE.md |

Hai demo cố ý không có soundtrack. Kiểm âm bằng tín hiệu test tổng hợp và PCM
decode; không coi kiểm đó là đánh giá nghệ thuật/âm thanh của một phim hoàn chỉnh.

## Vòng sửa lỗi có bằng chứng

| Phát hiện / cách tái hiện | Severity / priority | Expected → actual trước sửa | Sửa và kiểm lại |
|---|---|---|---|
| `expression_transition(...)(t sau end)` so tuple trạng thái cuối | minor / P2 | Endpoint giống hệt → có sai số -0.19999999999999996 | Face.blend trả trực tiếp endpoint; test PASS |
| Mở storyboard cảnh công viên | minor / P2 | Caption đọc rõ → chữ sáng chìm nền sáng | Đổi caption sang #233B50; mở lại storyboard |
| Mở frame 36 decode khi camera pan qua mép background | minor / P2 | Nền phủ viewport → lộ dải mép phải | Demo zoom 1.08 để giữ khung trong nền; rerender + full decode + mở lại ảnh |

Sau chỉnh camera demo, chạy lại test random-access của manifest (PASS) và render,
storyboard, strip, ffprobe/full decode. Không thay đổi code thư viện sau wheel test.

## Artifact và giới hạn

- Source/examples/tests/tools: `dist/MotionKit2D-v0.4.0.zip`.
- Wheel: `dist/motionkit2d-0.4.0-py3-none-any.whl`.
- Demo JSON/Python: `examples/episode.json`, `examples/director.py`.
- Log/report: `output/tests_v04_installed.txt`, `output/acceptance_v04.json`,
  `output/render_v04.txt`, `output/render_director_v04.txt`.
- Hướng dẫn API, schema runtime, khả năng procedural và các mục còn lại:
  [UPGRADE.md](UPGRADE.md).

Không commit/push/deploy. Không thay đổi project NEON hoặc ZIP đầu vào.
