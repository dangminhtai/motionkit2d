# MotionKit2D v0.3 — kết quả thực tế

## Bản bàn giao

- Version 0.3.0; wheel `dist/motionkit2d-0.3.0-py3-none-any.whl` đã build và cài
  trong `.venv-accept`, xác nhận import từ `Lib/site-packages` với version 0.3.0.
- ModernGL 5.13.0 và glcontext 3.1.0 cài trong môi trường này; không sửa Python global.
- Không commit/push/deploy và không sửa project video của người dùng trong lần nâng cấp này.

## Kiểm tra

| Hạng mục | Expected / actual | Trạng thái |
| --- | --- | --- |
| API v0.1/v0.2 | Rig, anchors, cue, timeline, text, audio waveform và DACL Windows không hỏng; suite hiện hữu đều qua | PASS |
| GPU upload/downsample | Ảnh không lật, giữ màu; chênh lệch Lanczos so CPU tối đa 3 mức màu trong phép thử noise seed cố định | PASS |
| GPU native | Primitive lõm, text, layer, alpha premultiplied hiển thị đúng các điểm kiểm tra | PASS |
| GPU transition | crossfade/dip/slide đúng thời gian global/local, lấy frame ngẫu nhiên nhất quán | PASS |
| Worker | Windows spawn trả đúng thứ tự, cả resize CPU lẫn GPU sau IPC | PASS |
| Optional dependency | Chặn import ModernGL trong subprocess; import thư viện và auto render CPU vẫn hoạt động | PASS |
| Fallback và file cũ | Auto về CPU khi GPU unavailable; ép GPU báo lỗi và giữ nguyên MP4 đích | PASS |
| Wheel cài thực tế | 23 test, không skip, chạy bằng package đã cài | PASS |
| CLI native auto | 60 frame 1080×1920, GPU Intel + NVENC, metadata/full decode đúng | PASS |
| CLI legacy auto | `loi_hoi_tham.py`, 264 frame 960×540, 4 CPU worker + NVENC; metadata/full decode đúng | PASS |
| Auto resize | Clip 6 frame 320×180 chọn GPU theo số đo median CPU 3.09 ms / GPU 2.31 ms; xuất/decode đúng | PASS |
| So ảnh | Đã mở `output/v03_final/cpu_gpu_comparison.png`, decode frame 30 từ hai MP4; bố cục, chữ và lớp không bị lật/mất | PASS (kiểm tra ảnh tĩnh) |
| Playback GUI | Không phát video trong ứng dụng xem phim để nghiệm thu chuyển động | NOT TESTED |
| AMD AMF | Probe báo thiếu DLL amfrt64.dll; máy không có GPU AMD, không kiểm full render AMF | N/A |
| Intel QSV | Probe encode thực tế một frame thành công; chưa benchmark/full render riêng QSV | PASS probe / NOT TESTED full render |
| GL trên RTX | OS hiện chọn Intel Iris Xe; chưa kiểm native GL trên RTX 3050 | NOT TESTED |

Log: `output/tests_v03_installed.txt` (23 test / OK), `output/build_v03.txt`,
`output/v03_native_cli.txt`, `output/v03_legacy_cli.txt`.
Đây là kiểm tra thư viện, không phải nghiệm thu nội dung video Bệnh kiều.

## Benchmark tuần tự, cùng workload

Lệnh: `.\.venv-accept\Scripts\python.exe tools/benchmark_v03.py --output output/v03_final`

Cùng source `examples/gpu_showcase.py`, 1080×1920, 60 frame, supersample 2×,
speed fast, quality numeric 18. Bao gồm khởi tạo/probe/worker và encode.
Native GPU raster dùng Intel Iris Xe (OpenGL 3.3), NVENC dùng RTX 3050.

| Pipeline | Thời gian | Render fps | So với CPU+x264 |
| --- | ---: | ---: | ---: |
| Pillow một worker + x264 | 16.22 s | 3.70 | 1.00× |
| Pillow + ép GPU resize + NVENC | 17.45 s | 3.44 | 0.93× |
| GPUCanvas + NVENC | 3.01 s | 19.93 | 5.39× |
| Pillow hai worker + NVENC | 9.08 s | 6.61 | 1.79× |

Cả bốn MP4 đều PASS metadata và full decode. JSON gốc:
`output/v03_final/benchmark.json`; log `output/benchmark_v03_final_log.txt`.
Các phép đo chạy một lần theo thứ tự, có ảnh hưởng cache và trạng thái máy;
không phải benchmark nhiều lần lấy khoảng tin cậy. Cùng numeric quality không
đảm bảo cùng bitrate/chất lượng giữa x264 và NVENC. Đây là tốc độ toàn pipeline,
không phải số đo riêng GPU so CPU ở chất lượng codec đã cân bằng.

## Giới hạn và hướng dùng

- Project cũ dùng `--workers auto --encoder auto --speed fast`, không cần gắn
  `gpu_paint` vào hàm có `.filter`/`.crop`/numpy tùy ý.
- Project mới dùng primitive tương thích có thể đặt `gpu_paint=paint` để tránh
  raster cả frame bằng Pillow. Đọc GPU.md về tập thao tác hỗ trợ.
- `auto` không ép GPU resize khi đường upload/readback chậm; encoder chọn độc lập.
- Font/asset Pillow ban đầu vẫn CPU, shader có sai khác raster nhỏ; chưa có
  zero-copy GL→NVENC. Tốc độ 5.39× không áp dụng mặc định cho mọi project.
- GPU explicit/callback lỗi hoặc encoder lỗi giữa chừng được báo, không tự retry
  và không thay thế MP4 đích cũ bằng file dở dang.
