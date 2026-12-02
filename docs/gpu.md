# GPU rendering và encoding

## Cài và chạy

Python >=3.10, FFmpeg/ffprobe trong PATH. Pillow/numpy vẫn bắt buộc; ModernGL là
extra tùy chọn, cần OpenGL phần cứng >=3.3. Không cần CUDA Toolkit cho backend này
hoặc NVENC qua FFmpeg. Driver và build FFmpeg phải hỗ trợ encoder.

```powershell
python -m pip install ".[gpu]"
python -m motionkit2d --devices
python -m motionkit2d examples/gpu_showcase.py --backend gpu --encoder nvenc --speed fast
python -m motionkit2d examples/loi_hoi_tham.py --workers auto --speed fast
```

Nếu dùng virtual environment, chạy các lệnh bằng Python trong môi trường đó.

`--devices` tạo GL context thật và encode thử một frame 1024×576 với từng encoder.
Khi render, probe lại theo kích thước/fps/preset thực tế. Có tên trong danh sách
`ffmpeg -encoders` chưa đủ để coi hardware encode dùng được.

## Các đường tạo hình

1. **Project cũ:** `paint(im,f)` tiếp tục nhận ảnh Pillow RGB 2×. Chữ, blur và
   hình vẫn được Pillow vẽ trên CPU. Có thể chia frame qua nhiều CPU worker,
   hoặc dùng GPU downsample, rồi hardware encode.
2. **Project GPU:** thêm `gpu_paint(canvas,f)` vào Scene. Geometry, gradient,
   sprite, ghép layer và transition chạy bằng OpenGL. Frame ở GPU cho đến sau
   downsample. Glyph/font được rasterize bằng Pillow lần đầu, lưu texture để
   ghép trên GPU ở các frame sau.
3. **SceneGraph:** đặt `gpu_native=True` để Character/Prop và drawable tích hợp
   dùng chung mô tả graph cho CPU/GPU. Node có clip, effect, opacity khác 1 hoặc
   callback Pillow khiến frame đó dùng đường CPU raster rồi upload.

```python
from motionkit2d import Scene, Video, draw, effects

def paint(im, f):
    draw.gradient(im, '#090D18', '#253C51')
    d = draw.draw(im)
    draw.oval(d, 512 + 80*f.t, 320, 110, 110, '#F12936')
    draw.text(im, 512, 130, 'Xin chào, tiếng Việt!', 48, style='bold')
    effects.wash(im, '#000000', max(0, (f.t-2.5)/.5))

# Cùng hàm dùng được khi chỉ gọi những thao tác hỗ trợ cả hai backend.
VIDEO = Video([Scene('GPU', 3, paint, gpu_paint=paint)])
```

Chỉ đặt `gpu_paint=paint` sau khi kiểm tra painter tương thích. Có `.filter`,
`.crop`, `ImageDraw.Draw`, numpy đọc pixel hoặc thao tác Pillow trực tiếp thì
giữ painter CPU hoặc viết callback GPU riêng. Không tự chuyển callback khi gặp lỗi;
lỗi lập trình phải được báo, thay vì âm thầm xuất cảnh khác.

## API hỗ trợ GPU

- `draw.draw`, `polygon` (polygon đơn, có thể lõm), `oval`, `rect`, `line`, `cubic`.
- `draw.gradient`, `stage`, `particles`, `person`, `heart`, `text`, `say`, `halo`, `paste`.
  Những asset tạo ảnh Pillow vẫn được CPU tạo rồi upload khi ghép.
- `effects.sprite`, `effects.wash`; sprite có scale/rotation/opacity/anchor.
- `canvas.clear(color)`, `canvas.layer(width,height)`, `canvas.sprite(...)`.
- `with canvas.layer(w,h) as layer:` tạo layer GPU và tự giải phóng sau sử dụng.
  Vẽ layer trước rồi dùng `effects.sprite(canvas,layer,...)` trong khối `with`.
  Không sample chính canvas đang làm đích. Layer phải thuộc cùng device.
- GPUCanvas dùng tọa độ design pixel; `size` là kích thước vật lý 2×, `width/height`
  là kích thước design. `paste(color,box)` nhận box vật lý như Pillow.

Text glow/focus blur ban đầu vẫn dùng Pillow. Sprite GPU dùng nội suy linear;
downsample cuối dùng shader Lanczos hai pass. Gradient không có dither ngẫu nhiên
như Pillow; nét và biên có thể khác vài pixel. Không cam kết giống từng byte.
Cache texture giới hạn mặc định 64 MiB mỗi render (một texture đơn quá lớn có thể
vượt giới hạn này); ảnh Pillow mutable được upload lại, tránh cache sai ảnh.

## Chọn chế độ và hiệu năng

| Tham số | Hành vi |
| --- | --- |
| `backend='auto'` | Ưu tiên native GPU scene. Legacy một worker: đo median 3 lần resize CPU và GPU upload/filter/readback sau warm-up, chỉ dùng GPU khi lợi >5%. Nhiều legacy worker: resize tại CPU worker. |
| `backend='gpu'` | Bắt buộc GL phần cứng; legacy scene vẫn vẽ bằng CPU rồi upload. Không fallback âm thầm nếu khởi tạo không được. |
| `backend='cpu'` | Pillow tạo hình/resize; encoder được chọn độc lập. |
| `encoder='auto'` | Probe NVENC → QSV → AMF → libx264, chọn encoder đầu tiên encode được. Đây là ưu tiên khả dụng, không benchmark mọi encoder. |
| `encoder='cpu'/'nvenc'/'qsv'/'amf'` | Chọn cụ thể; hardware không dùng được thì báo lỗi. |
| `speed='fast'/'balanced'/'quality'` | x264 veryfast/medium/slow; NVENC p1/p4/p7; QSV veryfast/medium/veryslow; AMF speed/balanced/quality. |
| `workers=1` | Mặc định Python API, phù hợp closure/video tạo trực tiếp trong chương trình. |
| `workers='auto'` | Mặc định CLI; tối đa 4 legacy worker, giới hạn theo kích thước và số frame; native GPU dùng một GL context. |
| `workers=N, project_path=...` | Reload project bằng spawn; cần VIDEO giống timeline truyền vào. Hàng đợi giới hạn theo số worker, trả frame đúng thứ tự. |

Worker chỉ chạy code project để tạo VIDEO, không chạy khối `if __name__=='__main__'`.
Đặt tác vụ ghi file/render trong khối main, tránh side effect khi import. Không sửa
VIDEO trong RAM rồi truyền cùng `project_path` khác nội dung; signature chỉ kiểm
kích thước, fps, timeline và tên scene, không kiểm closure. Nhiều worker yêu cầu
project deterministic và độc lập thứ tự lấy frame.

```python
from motionkit2d import render
report = {}
render(VIDEO, 'output/film.mp4', backend='auto', encoder='auto', speed='fast',
       workers='auto', project_path=__file__, report=report)
print(report)
```

`report` chứa backend, vendor/renderer GL, encoder thực, kết quả probe, lựa chọn
resize, workers, tổng giây và fps. Tổng thời gian gồm khởi tạo driver/probe/worker
và encode; không phải thời gian shader riêng.

`crf` giữ tương thích chữ ký cũ, là quality 0–51: x264 dùng CRF, NVENC VBR-CQ
(0 chuyển thành CQ 1 để tránh chế độ auto), QSV global_quality, AMF CQP.
Cùng một số không có nghĩa cùng bitrate hoặc chất lượng giữa encoder.

## Thiết bị và giới hạn

GL renderer do driver/OS chọn; trên máy hybrid có thể là Intel trong khi NVENC
dùng NVIDIA. Kiểm tra `--devices` và report thay vì suy luận từ `nvidia-smi`.
Trên Windows, có thể chọn GPU hiệu năng cao cho Python trong Graphics settings,
khởi động lại Python rồi kiểm tra renderer; thư viện không tự sửa cấu hình hệ thống.

Đường FFmpeg vẫn nhận RGB từ RAM: đây không phải zero-copy GPU→NVENC. Nhiều lớp
Pillow, blur và đọc pixel vẫn có thể là nút thắt. Upload/readback có thể chậm hơn
CPU resize, nhất là iGPU hoặc frame nhỏ. Tùy workload, CPU song song + NVENC có
thể nhanh hơn GPUCanvas.

Benchmark tái lập:

```powershell
python tools/benchmark.py --mode export
python -m unittest discover -s tests -v
```

Chế độ export so CPU một worker với CPU nhiều worker, rồi thêm GPU upload và
GPU native khi có thiết bị. Encoder dùng chế độ auto và được ghi trong report.
Kết quả ở `output/benchmark.json`; MP4 trong `output/benchmark-media/` được kiểm
metadata/full decode. Dùng `--project` để chọn workload, `--mode frames` để chỉ
đo frame pipeline mà không encode. Đây không phải tốc độ bảo đảm cho mọi project.

Nguồn API: [ModernGL](https://moderngl.readthedocs.io/en/stable/reference/context.html),
[NVENC/FFmpeg](https://docs.nvidia.com/video-technologies/video-codec-sdk/13.1/ffmpeg-with-nvidia-gpu/index.html).
