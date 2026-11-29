# MotionKit 2D · Tra cứu API

Import các kiểu dữ liệu từ `motionkit2d`. Các hàm vẽ nằm ở `draw`, đạo cụ ở `assets`, hiệu ứng ở `effects`, preset cảnh ở `presets`.

## Timeline

| API | Cách dùng |
| --- | --- |
| `Video(scenes, width=1024, height=576, fps=30, background="#07090B")` | Khai báo chuỗi cảnh. Kích thước đầu ra chẵn. |
| `Scene(name, seconds, paint, transition=None, still=None)` | `paint(im, f)` vẽ vào ảnh RGB. `still` tính theo giây trong cảnh và dùng cho storyboard. |
| `Frame` | `f.t` là giây trong cảnh, `f.time` là giây toàn video, `f.progress` chạy 0–1. `f.index` là frame toàn video, `f.local_index` là frame trong cảnh. Còn có `fps`, `width`, `height`, `scene_frames`. |
| `Transition(kind="crossfade", seconds=.35, ease="smooth", color="#000000")` | Gắn ở cảnh tiếp theo. Hỗ trợ `crossfade`, `dip`, `slide`. |
| `layers(background, art, lettering)` | Ghép các hàm vẽ theo thứ tự từ dưới lên. |
| `video.frame(index)` / `video.stills()` | Ảnh RGB đúng kích thước xuất, hoặc cặp chỉ số frame và caption đại diện từng cảnh. |

Mỗi cảnh được làm tròn sang số frame gần nhất. Chuyển cảnh dùng đoạn đầu của cảnh nhận, với hình cuối của cảnh trước giữ nguyên trong lúc trộn. Cách này giữ tổng thời lượng theo tổng các cảnh đã làm tròn. Muốn phong cách phim cắt cảnh tức thời thì bỏ tham số `transition`. Một preset chỉ là hàm vẽ và có thể xếp cùng bất kỳ lớp nào.

## Nền và đạo cụ

| API | Cách dùng |
| --- | --- |
| `draw.stage(im, t, theme="green", floor=None, seed=541, dust=60, focus=(.5,.5))` | Nền và hạt bụi. Theme có `green`, `warm`, `plum`, `blue`. `floor` là tọa độ y tùy chọn. `focus` là tỷ lệ tâm sáng theo ngang và dọc. |
| `draw.gradient(im, edge, center, focus=(.5,.5))` / `draw.particles(im, t, seed=541, count=60, color=..., opacity=.8)` | Tự chọn màu nền và lớp hạt. |
| `presets.stage_painter(...)` / `presets.spotlight_painter(x=None, y=64, floor=None, spread=1, pole=180, fade=.55)` | Trả hàm vẽ sân khấu hoặc nền có cột đèn. |
| `presets.title_card(title, subtitle="", theme="plum", accent=..., title_size=None, subtitle_size=None)` | Trả hàm vẽ tiêu đề chính và phụ vào giữa cảnh. Với câu dài, đặt cỡ chữ hoặc xuống dòng bằng các lệnh chữ riêng. |
| `draw.lamp(im, amount=1, x=476, y=64, floor=512, pole=180, spread=1)` | Đèn sân khấu. `x,y` là bóng đèn. `pole` là khoảng cách cột sang trái. |
| `draw.person(im, x, y, s=1, kind="female", color=..., pose=False, has_heart=True, hair=True, light=0)` | Silhouette neo chân tại `x,y`. Dáng `female` cao khoảng 215 px ở scale 1, `male` khoảng 295 px. Đặt `pose=True` để đưa tay. `hair` và `has_heart` áp dụng cho dáng váy. |
| `draw.heart(im, x, y, s, c=..., cracked=False)` | Tim thường hoặc nứt, `s` là bề ngang gần đúng. |
| `draw.eye(im, x, y, scale=1, opening=1, green=0, opacity=1, reflection=False)` | Mắt cách điệu. `opening` và `green` chạy 0–1. `scale=1` cho mắt rộng khoảng 832 px. |
| `assets.Message(text, at=0, sent=False)` và `assets.phone_chat(t, messages, name="Tin nhắn", avatar=...)` | Tạo điện thoại chat. Liệt kê tin theo thứ tự. Tin tự xuống dòng, loại tin cũ khỏi màn hình khi hết chỗ. |
| `assets.phone_feed(time="04:51", header="Bảng tin", author="Bạn bè", caption="", reaction="", picture=None)` | Feed một bài đăng. `picture` nhận ảnh PIL. Mặc định dùng hình hoàng hôn vẽ bằng code. |
| `assets.place_phone(im, phone, x, y, tilt=0, amount=1, scale=1)` | Đặt điện thoại từ hai hàm trên, xoay theo độ. Lớp gốc rộng 296 px và cao 534 px gồm cả lề. |
| `assets.full_lemon(im, x, y, s)` / `assets.lemon_slice(im, x, y, rx, ry, phase=0)` | Quả nguyên hoặc một lát chanh. `phase` là radian. |
| `assets.balance(im, x, floor, scale=1, tilt=13)` | Vẽ cân và trả hai cặp `(x,y)` để đặt vật lên đĩa. `tilt` tính bằng độ. |
| `assets.capsule(im, x, y, w, h, value, fill=..., stroke=..., c=..., size=15)` | Nhãn ngắn, neo giữa tại `x,y`. |

Rắn dùng đường thân hướng từ đuôi tới đầu. Dựng đường bằng `assets.crawl(head, y, length, t, waves=3.7)`, `assets.coil(cx, bottom, top, rx, ry, turns, t)` hoặc `assets.orbit(cx, cy, rx, ry, start, span)`. Quỹ đạo riêng nhận `assets.snake_geometry(sample, count=221)`, trong đó `sample(u)` trả `(x,y,depth)` với u trong khoảng 0–1.

Vẽ bằng `assets.snake(im, path, width=9, progress=1, t=0, darkness=0)`. Dùng `progress` để hiện dần thân và `t` để chạy lưỡi. Khi rắn quấn quanh vật, gọi `assets.coil_at(im, path, paint_prop, width=9, progress=1, t=0)`. `paint_prop` là hàm không tham số, vẽ vật vào `im` giữa hai nửa thân rắn.

## Chữ và hiệu ứng

| API | Cách dùng |
| --- | --- |
| `draw.text(im, x, y, value, size=36, c=..., style="regular", align="center", amount=1, glow=False, tracking=0, focus=1)` | Một dòng. `value` là chuỗi hoặc dãy cặp `(text, color)`. `style` nhận `regular`, `bold`, `sans` hoặc đường dẫn font TTF. `align` nhận `left`, `center`, `right`. Khoảng cách dấu câu do nội dung quyết định. |
| `draw.say(im, t, start, x, y, value, size=36, duration=.32, ...)` | Chữ hiện và giảm blur trong `duration` giây. Dùng một lệnh cho mỗi dòng. |
| `tween(t, start, end, before=0, after=1, ease="smooth")` | Nội suy số, tọa độ tuple hoặc màu RGB. Nếu `start==end`, đổi giá trị ngay tại mốc. |
| `Track(Key(time, value, ease), ...)(t)` | Chuỗi keyframe. Dùng easing ở key đầu của mỗi đoạn. Có `linear`, `smooth`, `in`, `out`, `in_out`. |
| `effects.layer(w, h)` / `effects.sprite(im, image, x, y, scale=1, rotation=0, opacity=1, anchor=(.5,.5))` | Lớp RGBA 2× và công cụ đặt lớp. `anchor` là điểm neo tương đối. Xoay dương ngược chiều kim đồng hồ. Ảnh ngoài nên được chuẩn bị ở 2× kích thước dự kiến. |
| `draw.halo(im, x, y, rx, ry, color, amount)` | Quầng sáng elliptical, `rx` và `ry` là bán kính. |
| `effects.ripple(im, x, y, t, start=0, duration=1, radii=(12,125), color=..., width=1.5, count=3, gap=.14, opacity=.6)` | Vòng sáng loang và tan theo thời gian. |
| `effects.wash(im, color, opacity)` | Trộn cả cảnh về một màu. Dùng với tween để fade cuối. |
| `draw.draw(im)`, `draw.oval`, `draw.rect`, `draw.line`, `draw.polygon`, `draw.cubic` | Primitive cho đạo cụ mới. Lấy đối tượng vẽ bằng `d = draw.draw(im)`, rồi gọi `draw.line(d, points, color, width=2)`. Giữ tọa độ thiết kế, thư viện nhân 2 khi vẽ. |

### Một lớp riêng có xoay, scale và fade

```python
from motionkit2d import draw, effects, tween

def emblem(im, f):
    art = effects.layer(144, 144)
    draw.heart(art, 72, 72, 66)
    k = tween(f.t, .1, .8, 0, 1, ease="out")
    effects.sprite(im, art, f.width/2, f.height/2,
                   scale=.72+.28*k, rotation=-12*(1-k), opacity=k)
```

## Xuất và kiểm tra

| API | Kết quả |
| --- | --- |
| `render(video, path, crf=18, audio=None, progress=None)` | MP4 H.264 yuv420p. Callback tiến độ nhận `(đã_xong, tổng)`. |
| `save_frame(video, index, path)` | Một PNG. |
| `storyboard(video, path, columns=3, tile_width=360)` | PNG gồm các frame gốc đại diện cho mỗi cảnh. |
| `verify(video, path, audio=False)` | Metadata đối chiếu với timeline và kết quả giải mã toàn bộ. |
