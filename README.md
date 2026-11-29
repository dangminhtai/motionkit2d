# MotionKit 2D v1.0

Đọc [V1.md](V1.md) cho public API contract, roadmap v0.5–v1.0,
constraints/navigation, morph/particles/physics, mixer/loudness/TTS adapters,
manifest includes/preflight, QC CLI, benchmark và nghiệm thu.

Các phần v0.4 dưới đây giữ lại để hướng dẫn API nền tảng.

v0.4 bổ sung Character Builder/Face/action channels, SceneGraph/Camera2D,
environment có anchor, effect/transition registry, AnimatedText, audio envelope/
ducking/beat analysis, JSON compiler và quality diagnostics. Giữ API v0.3.
Chi tiết năng lực thực tế, JSON contract và các phần roadmap chưa hoàn tất:
[UPGRADE.md](UPGRADE.md). Bằng chứng nghiệm thu: [acceptance_v04.md](acceptance_v04.md).

```powershell
python -m pip install -e ".[gpu,quality]"
python -m motionkit2d examples/episode.json --backend cpu --encoder cpu --workers 2
python -m motionkit2d examples/director.py --storyboard
```

Thư viện Python dựng motion graphics 2D bằng code: tra asset, tạo nhân vật,
gắn đạo cụ theo điểm neo, đồng bộ hành động qua cue và xuất MP4 H.264.
API v0.1 (`draw.person`, `Scene`, `Transition`, `Video`, CLI) tiếp tục dùng được.

v0.3 bổ sung GPUCanvas (OpenGL), downsample Lanczos bằng shader, encoder phần
cứng NVENC/QSV/AMF và render frame Pillow song song trên Windows/Linux.
`auto` chọn đường dùng được: với project Pillow một worker, đo CPU resize so với
GPU upload/filter/readback; với nhiều worker giữ resize trên CPU để giảm IPC.
Scene có `gpu_paint` dùng đường vẽ GPU; `paint` vẫn là fallback CPU.

```powershell
python -m pip install ".[gpu]"
python -m motionkit2d --devices
python -m motionkit2d examples/gpu_showcase.py --backend gpu --encoder nvenc --speed fast
python -m motionkit2d examples/loi_hoi_tham.py --workers auto --encoder auto --speed fast
```

Đọc [GPU.md](GPU.md) để biết cách chuyển painter sang GPU, giới hạn và lệnh đo
tốc độ. CLI in backend/thiết bị/encoder thực tế, số worker và thời gian render.
Pillow tùy ý trong project cũ không tự chuyển thành GPU; tốc độ phụ thuộc cảnh
và chi phí truyền ảnh. Không có ModernGL hoặc GPU thì `auto` dùng CPU.

Mở trước `output/vao_lop_storyboard.png`, sau đó xem `output/vao_lop.mp4` và
`output/vao_lop_doc.mp4`. Hai bản dùng chung choreography trong
`examples/classroom.py`; bản dọc đổi ngoại hình và layout.

## Cài và chạy — PowerShell

Python >=3.10, FFmpeg có libx264 và ffprobe trong PATH. Từ thư mục repo:

```powershell
python -m build --wheel --no-isolation
python -m venv --system-site-packages .venv-accept
.\.venv-accept\Scripts\python.exe -m pip install --no-deps --force-reinstall .\dist\motionkit2d-1.0.0-py3-none-any.whl
# GPU là dependency tùy chọn; bỏ dòng này nếu chỉ cần CPU.
.\.venv-accept\Scripts\python.exe -m pip install "moderngl>=5.12,<6"
# Nếu môi trường chưa có Pillow/numpy: bỏ --no-deps ở lệnh trên.
.\.venv-accept\Scripts\python.exe -m motionkit2d --catalog
.\.venv-accept\Scripts\python.exe tools\acceptance.py
# Nghiệm thu thêm API và JSON demo v0.4:
.\.venv-accept\Scripts\python.exe tools\acceptance_v04.py
```

`acceptance.py` chạy suite từ wheel đã cài, tạo âm thử nguyên bản, render cả demo
cũ lẫn hai biến thể mới bằng CLI, xuất storyboard và 12 frame liên tiếp quanh
frame thả, ffprobe/full decode và kiểm tra waveform. Log ở `output/tests_installed.txt`,
metadata/tín hiệu ở `output/acceptance_results.json`. Dependencies runtime là
Pillow và numpy; build cần setuptools, wheel, build.

Chạy riêng từng bước với interpreter đã cài package:

```powershell
python examples\make_demo_audio.py
python -m motionkit2d examples\vao_lop.py
python -m motionkit2d examples\vao_lop_doc.py
python -m motionkit2d examples\vao_lop.py --verify
python -m motionkit2d examples\vao_lop.py --strip 79:91
python -m motionkit2d examples\vao_lop.py --frame 84
python -m motionkit2d examples\loi_hoi_tham.py --storyboard
python -m unittest discover -s tests -v
```

Với môi trường riêng, thay `python` bằng `.\.venv-accept\Scripts\python.exe`.
`--audio file.wav` vẫn ghép track cũ; `Video(audio=...)` thêm các cue độc lập.
Không có nguồn audio thì xuất im lặng. Dùng `--expect-audio` khi verify video có
track được thêm qua `--audio`. CLI tự nhận audio khai báo trong `VIDEO`.

## Dự án mới

```python
from motionkit2d import Character, Appearance, Transform, Scene, Video, draw, walk

student = Character(Appearance(shirt='#A66E83', hairstyle='long'),
    pose=lambda t: walk(t), transform=lambda t: Transform(100+50*t, 420))

def paint(im, f):
    draw.stage(im, f.t, theme='blue', floor=420)
    student.draw(im, f.t)

VIDEO = Video([Scene('Đến lớp', 4, paint)], width=960, height=540)
```

Tra `API.md` cho rig, pose, anchor, custom asset, cue, layout, audio và quy ước
frame chuyển cảnh. `PROMPT.md` hướng dẫn agent nhận brief mới.

## Thiết kế và giới hạn

- Canvas raster 2×; tọa độ API là design pixel, gốc trên trái. Scale >0, rotation
  dương ngược chiều kim đồng hồ; flip phản chiếu theo trục x local.
- Rig 2D procedural, action channels và facial expression. Reach dùng IK hai đoạn dài 39 pixel,
  báo lỗi khi đích vượt tầm. Tỉ lệ thân/chân/đầu, màu và kiểu tóc có cấu hình riêng.
- Attachment lấy mẫu theo thời gian, giữ vị trí/hướng/scale khi thả;
  chưa có va chạm, trọng lực hay bộ tự lập kế hoạch từ ngôn ngữ tự nhiên.
- Text đo glyph, chuẩn hóa NFC, wrap và shrink; vượt giới hạn ở cỡ tối thiểu
  sẽ báo lỗi để người viết sửa bố cục.
- Registry Python cho project đăng ký package.name. Dự án Python chạy code trực tiếp.
- AudioCue nhận file có sẵn, trim/loop/fade/envelope và cue-based ducking; không có TTS.
  Mix giữ gain riêng (`normalize=0`); chọn volume để tránh clipping.
- Transition mặc định đóng băng cảnh trước như v0.1; `mode='overlap'`
  cho cả hai cảnh chuyển động. Không hỗ trợ ba cảnh chồng nhau.

Chi tiết nghiệm thu, ảnh đã mở và các hạn chế: `acceptance.md`.

Đã sửa lỗi Windows: renderer cũ di chuyển MP4 từ thư mục tạm riêng khiến
desktop user không có quyền đọc file do tài khoản sandbox tạo. Renderer hiện
tạo staging trực tiếp ở thư mục xuất để kế thừa quyền. Có regression test DACL;
chi tiết tái hiện và khắc phục trong `acceptance.md`.
