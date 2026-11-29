# MotionKit 2D

Thư viện Python để viết video motion graphics bằng code. Tách cảnh, chuyển động và xuất video khỏi phần kịch bản. Có sẵn các thành phần hình học từ **Ghen Tị** để ghép với chữ, màu và chuyển động mới.

Xem bản demo ba cảnh trong `output/loi_hoi_tham.mp4` và storyboard cùng thư mục. Toàn bộ video demo gọi thư viện từ `examples/loi_hoi_tham.py`.

## Cài và chạy

Dùng Python 3.10 trở lên và FFmpeg có `libx264`, đặt `ffmpeg` và `ffprobe` trong PATH. Đã chạy thực tế với Python 3.12 và FFmpeg 7.1.5.

Giải nén gói, mở terminal trong thư mục chứa file này, rồi chạy:

```sh
python -m pip install .
python -m motionkit2d examples/loi_hoi_tham.py --storyboard
python -m motionkit2d examples/loi_hoi_tham.py
python -m motionkit2d examples/loi_hoi_tham.py --verify
```

Xuất một khung hình bằng `python -m motionkit2d examples/loi_hoi_tham.py --frame 79`. Thêm `--output đường_dẫn` nếu cần đổi tên file. Mặc định MP4 im lặng. Thêm `--audio nhac_nen.wav` để ghép một track AAC từ file đã có. Nhạc dài được cắt theo video, nhạc ngắn được đệm im lặng. Khi kiểm tra video có nhạc, dùng `--verify --expect-audio`.

## Video mới

Tạo một file riêng, ví dụ `bai_moi.py`. Khai báo `VIDEO` và một hàm vẽ cho mỗi cảnh.

```python
from motionkit2d import Scene, Transition, Video, draw, presets, tween

def arrival(im, f):
    draw.stage(im, f.t, theme="blue", floor=500)
    x = tween(f.t, 0, 1.2, 340, 512, ease="out")
    draw.person(im, x, 500, color=draw.PINK, has_heart=False)
    draw.say(im, f.t, .3, 512, 115, "Bắt đầu từ đây", 56, style="bold")

VIDEO = Video([
    Scene("Bước đầu", 2.5, arrival),
    Scene("Tiêu đề", 2, presets.title_card("Chương tiếp theo"),
          Transition("crossfade", .45)),
], width=1024, height=576, fps=30)
```

Dùng `python -m motionkit2d bai_moi.py` để render. Để làm với agent, đính kèm gói ZIP và dùng mẫu trong `PROMPT.md`. Phần tra cứu chữ ký và ví dụ cho từng nhóm hàm nằm trong `API.md`.

## Có sẵn

| Nhóm | Thành phần |
| --- | --- |
| Cảnh và timeline | Khung hình lấy theo chỉ số, cảnh tùy ý, xếp lớp, preset sân khấu, đèn và bảng tiêu đề |
| Nhân vật và đạo cụ | Silhouette hai dáng, tư thế đưa tay, trái tim, mắt, rắn bò/cuộn, điện thoại chat/feed, chanh, cán cân |
| Tạo hình | Nền gradient, hạt bụi theo seed, đường Bézier, nét bo, chữ tiếng Việt nhiều màu, glow |
| Chuyển động | Keyframe và easing, tọa độ, màu, scale, xoay, opacity, vòng sáng, chữ hiện dần và giảm blur |
| Chuyển cảnh | Crossfade, dip qua màu, trượt ngang hoặc cắt trực tiếp |
| Bàn giao | MP4 H.264, frame PNG, storyboard, kiểm tra metadata và giải mã toàn bộ |

Tọa độ dùng pixel thiết kế với gốc trên trái. Canvas vẽ nội bộ ở 2× và thu về đúng kích thước xuất. Layout do cảnh quyết định. Khi đổi từ ngang sang dọc, dùng `f.width` và `f.height` để đặt lại bố cục. Hai chiều phải chẵn để xuất yuv420p. Thư viện dùng 2D raster supersampling. Audio nhận một track có sẵn. Tệp dự án là mã Python và được CLI chạy trực tiếp.

Kiểm thử sau khi cài bằng `python -m unittest discover -s tests -v`.
