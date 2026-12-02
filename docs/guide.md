# MotionKit2D 1.x API guide

## Public API contract

- Import từ `motionkit2d` hoặc module cụ thể. Giữ các đường import cũ của v0.3/v0.4.
- Design pixels, gốc trái trên, giây, rotation CCW, scale >0. Raster API dùng `draw.S=2`.
- Tất cả motion/particle/physics sampling là hàm của t; đọc frame ngược/ngẫu nhiên
  không được làm đổi kết quả. Physics bounce replay bước cố định từ trạng thái đầu.
- Scene callbacks vẫn là escape hatch. SceneGraph là optional, không yêu cầu chuyển
  project cũ. Trong SceneGraph, painter dùng các helper `draw.rect`, `draw.line`,
  `draw.oval`, `draw.polygon`, `draw.text` và `draw.paste` nhận tọa độ local; vùng
  raster bao phủ phần viewport nhìn thấy sau transform. Character/Prop/Attachment
  được vẽ trực tiếp bằng transform cuối. Callback thao tác Pillow trực tiếp
  (`ImageDraw`, đọc pixel, filter hoặc phụ thuộc `image.size`) chưa có hợp đồng
  tọa độ local mới. Đặt `Node(..., painter_mode='legacy')` để giữ ảnh Pillow
  cỡ viewport và cách vẽ cũ; phần nằm ngoài ảnh vẫn bị clip trước transform.
  Chuyển sang helper hoặc drawable có bounds khi cần tránh clipping.
  `Node.bounds` trên leaf dùng helper là vùng nội dung local đáng tin cậy; renderer
  chỉ raster/composite phần bounds cắt viewport, nới 2 design pixel. Nội dung
  nằm ngoài bounds có thể bị cắt, nên bounds phải bao đủ cả nét vẽ.
- Manifest runtime giữ schema_version **1** (integer); engine v1 không đổi schema lên 1.0.
  API JSON version độc lập package version. Unknown field/cycle/NaN bị reject.
- Trong series 1.x giữ tên và positional arguments hiện hữu. Thay đổi breaking cần
  major version; extension thêm optional keyword/registry. Module nội bộ `_...` không
  có cam kết API. Tên asset mặc định và anchor cũ được giữ.
- Lỗi cấu hình báo ValueError/ManifestError; tên registry không có báo KeyError.
  Lỗi external tool có thể là OSError/subprocess.CalledProcessError. Không nuốt lỗi
  rồi báo đã render hoặc ghi đè file đích khi tác vụ thất bại.

## Cài/chạy

```powershell
python -m pip install -e ".[gpu,quality]"
python -m motionkit2d examples/episode.json --validate
python -m motionkit2d examples/animation.py --backend cpu --encoder cpu --workers 2
python -m motionkit2d examples/animation.py --quality --qc-video output/animation.mp4 --output output/qc.json
python -m unittest discover -s tests -v
python -m build --wheel --no-isolation
python tools/package_release.py
```

`--quality`: exit 0 PASS, 1 FAIL, 2 INCOMPLETE. Findings và coverage là dữ liệu nghiệm
thu kỹ thuật; cảnh đen/cut có chủ ý vẫn có thể bị heuristic báo lỗi. Chưa có bounds
hoặc graph không thể kiểm thì không đánh PASS cho kiểm đó. QC không thay creative review.

## Timed karaoke and alpha output

`WordTiming(text, start, end, source='provided')` uses seconds relative to
`AnimatedText.start`. Set `source='reviewed'` after manual checking; other
labels are `provided`, `whisper`, `tts` and `estimated`. Pass intervals as
`word_timings` to a karaoke `AnimatedText`, or load the JSON list with
`load_word_timings(path)`. The words must match the text in
order and the intervals cannot overlap. Without intervals, karaoke still uses
the older estimated equal spacing; it is not word alignment.
`WhisperWordAligner(model='base', language='vi').align(audio, transcript)` is an
optional offline adapter using a locally available OpenAI Whisper model. It
returns predicted word intervals only when recognized words match the supplied
transcript; review the timing before publishing subtitles. The
[Vietnamese audio sample](../verification/speech_vi.mp3) and
[provider word boundaries](../verification/speech_vi.json) show the expected
input format. They are TTS metadata, not manually audited phonetic boundaries.
Whisper's
`word_timestamps=True` is documented in its [transcribe implementation](https://github.com/openai/whisper/blob/main/whisper/transcribe.py).

For transparent frames, construct `Video(..., alpha=True,
background=(0, 0, 0, 0))`. `save_png_sequence(video, directory)` retains RGBA
and accepts odd dimensions. `render_alpha(video, path.webm)` encodes VP9 alpha;
`verify_alpha(video, path.webm)` decodes with `libvpx-vp9` and compares every
alpha frame with the source. VP9/yuva420p requires even dimensions. MP4/H.264
rejects an alpha video rather than discarding transparency. WebM alpha mixes
`AudioCue` tracks into Opus and verifies the audio decode.

CLI: `--png-sequence` writes a new directory; `--alpha-webm` writes VP9 WebM.

`Video.frame(index, backend='gpu')` returns the same GPU renderer output used
by export. `save_frame`, `storyboard` and `frame_strip` accept the same backend;
the CLI `--backend` applies to these modes. GPU readback currently returns RGB,
so alpha projects require the CPU frame path. A scene without `gpu_paint` still
uploads its CPU painter to the GPU; it is not native GPU drawing.
`SceneGraph(..., gpu_native=True)` can render built-in Character/Prop style
drawables from the same graph on GPU when nodes have full opacity and no clip
or effect. The capability check happens before painting; unsupported frames
use CPU raster/upload. Arbitrary Pillow callbacks still use CPU. Complex
transitions composite frames read from the selected GPU backend.
The export report distinguishes `gpu_native_scene_paints` from
`gpu_raster_scene_uploads`; `gpu_scene_fallback` names the CPU upload path when
used. A configured native graph may still upload a frame if its content needs
clip, opacity, text or effects. `examples/integrated.py` exercises that path.

`python -m motionkit2d project.py --preview` serves a browser preview on
`127.0.0.1` with play, frame seek, scene selection, bounds/anchor overlay and
manual reload. The page displays the selected backend, actual rendered frame
size, timeline fps, per-frame render time and cache hits. CSS may scale the
image in the browser; the server renders at the video's full resolution. The project runs in a
separate worker process. When a reload has a syntax error, the last valid
project remains available and the error appears in the preview. File changes
to the project trigger reload. Python projects can declare
`PREVIEW_ASSETS = ['assets/photo.png']` to watch additional files. Reload
re-executes the project file and local imported Python modules. The frame
cache is limited to 64 MiB. Anchor markers cover built-in characters and props.

## Spatial / choreography

```python
from motionkit2d import Rect, MotionPath, find_path, Character
region = Rect(0, 0, 400, 300)
points = find_path((0, 0), (400, 300), region, [Rect(190, 0, 20, 200)], cell=10)
path = MotionPath(points, speed=80)
actor = Character().move_to(path).perform(body='walk')
```

Navigation là A* bốn hướng, endpoint trên grid, obstacle đóng và có clearance.
Không tự gọi pathfinding khi move_to; caller quyết định vùng và footprint.
`align`/`contain` trả Transform, không âm thầm sửa node; `collisions(graph,t)` trả
cặp AABB giao nhau, kể cả quan hệ group/child; caller lọc collision layer theo nhu cầu.

`Choreography(prop)` tạo một drawable duy nhất cho prop: `pick_up(actor, at=...)`,
`hand_over(other, at=...)`, `place(at=...)` hoặc `release(at=..., gravity=...)`.
Các sự kiện kiểm tra tiếp xúc và transform liên tục; vị trí/velocity thả lấy từ
world transform của người đang giữ. Sampling theo thời gian độc lập thứ tự frame.
`approach(actor, path)` dùng `Character.move_to` và `MotionPath` có sẵn. Xem
`examples/interactions.py` để chạy ba tình huống đầy đủ.
`examples/integrated.py` kết hợp camera, tương tác prop, karaoke có timestamp,
preview và export trong cùng một `VIDEO`.
`Attachment(..., preserve_world=True)` giữ scale/rotation/flip của prop tại
thời điểm gắn rồi theo transform của target; mặc định cũ vẫn dùng transform
tương đối của child.

## Animation / particles / physics

```python
from motionkit2d import Ballistic, Emitter, spring, morph_polygon
point = Ballistic((100, 20), (60, -30), (0, 180))(.5)
ground_point = Ballistic((0, 0), (30, 0)).bounce(1, floor_y=180, restitution=.6)
value = spring(.4, initial=0, target=1, damping=.5)
polygon = morph_polygon(((0,0),(40,0),(20,40)), ((0,0),(80,0),(40,80)), .5)
hearts = Emitter(position=lambda t: (100+20*t, 80), rate=20, lifetime=1,
    burst=5, shape='heart', seed=8, stop=2)
```

Morph nội suy **tọa độ vertex**, không gọi crossfade là morph. Hai polygon cần
số vertex tương ứng; caller chịu trách nhiệm winding/correspondence. Emitter đặt
position tại thời điểm sinh nên có thể tạo trail. Burst và floating hearts dùng
cùng cơ chế seed. Ground collision là mô hình đơn giản, không phải rigid-body world.

Hiệu ứng wave/glow/reveal/color_grade được đăng ký chung `effects_registry`;
parameters nhận từ JSON như các effect v0.4. Lighting ở mức raster effect và metadata.

## Audio / TTS

```python
from motionkit2d import AudioCue, mix_audio, loudness, normalize_audio, BeatTrack
mix_audio([AudioCue('voice.wav', kind='voice'),
    AudioCue('bgm.wav', kind='bgm', volume=.3, loop=True, ducking=.2)],
    'mix.wav', seconds=10)
normalize_audio('mix.wav', 'master.wav', target_lufs=-16, true_peak=-1)
measurements = loudness('master.wav')
```

Loudness dùng FFmpeg loudnorm hai lượt, không tự gán RMS thành LUFS. Silence trả
measurement None và normalize báo lỗi. TTS: `SpeechSynthesizer(provider)` gọi
`provider(text, temporary_wav_path, **options)`. Provider phải ghi PCM WAV hợp lệ;
engine kiểm trước khi publish atomic. Core không tự chọn giọng, gọi mạng hay lấy key.
BeatTrack dùng time của BeatMap làm keyframe. Onset/BPM estimator vẫn là heuristic;
Whisper là adapter nhận dạng tùy chọn, trả mốc dự đoán khi transcript khớp.
Karaoke chỉ chia đều thời gian hold khi không có `word_timings`.

## Manifest và preset

`includes: ["scene_a.json", ...]` ghép scenes/audio theo thứ tự, resolve audio path
theo từng file. `preset_files` chứa node-config maps. Preset trùng bị reject;
video settings của file ngoài cùng override settings của include. Mỗi include phải
khai báo schema_version 1, cycle và depth >32 bị reject. Dữ liệu không import code.
`preflight` kiểm node/camera/property mỗi frame và audio source; không thay render test.

PresetLibrary vẫn đọc được catalog project với explicit adapters. 41 preset NEON
là dữ liệu thiết kế riêng; schema của chúng không chứa đủ transform/choreography
để engine tự dựng mọi tập. Không nhúng concept kênh vào engine, không công bố 41/41
đã render. Đó là integration ở tầng project, không phải public engine API.

## Drawing, timeline and rig details

Import các kiểu dữ liệu từ `motionkit2d`. Các hàm vẽ nằm ở `draw`, đạo cụ ở `assets`, hiệu ứng ở `effects`, preset cảnh ở `presets`.

### GPU và hardware encode

- `Scene(..., gpu_paint=None)`: callback tùy chọn nhận GPUCanvas cùng Frame. `paint`
  vẫn bắt buộc, dùng làm fallback CPU và preview/storyboard. Chỉ callback GPU mới
  nhận canvas GPU; code Pillow tùy ý trong callback CPU giữ nguyên.
- `render(video,path,crf=18,audio=None,progress=None,backend='auto',encoder='auto',
  speed='balanced',workers=1,project_path=None,report=None)`: encoder và backend
  độc lập. `backend`: auto/cpu/gpu; `encoder`: auto/cpu/nvenc/qsv/amf; `speed`:
  fast/balanced/quality. `workers`: số nguyên dương hoặc auto, cần project_path
  nếu dùng nhiều process. `report` là dict nhận backend/thiết bị/encoder/timing.
- `gpu_info()`: tạo context để trả `{available,vendor,renderer,version}` hoặc reason.
- `GPUCanvas`: tạo qua renderer hoặc `canvas.layer()`, không khởi tạo rời device.
- CLI: `--devices`, `--backend`, `--encoder`, `--speed`, `--workers`.
- `Video.frame`, `save_frame`, `storyboard`, `frame_strip` vẫn dùng painter CPU.
- `auto` fallback khi khởi tạo không dùng được; callback lỗi hoặc encode đang chạy
  bị lỗi sẽ được báo, giữ nguyên file đích cũ. Không tự retry toàn video.

Chi tiết callback, primitive hỗ trợ, chọn thiết bị, probe resize và giới hạn:
[GPU guide](gpu.md). GPU extra: `pip install ".[gpu]"`. Import/API CPU vẫn dùng được
khi không cài ModernGL. Font rasterization và một số asset vẫn dùng CPU; không
khẳng định toàn bộ project cũ trở thành GPU.

### Timeline

| API | Cách dùng |
| --- | --- |
| `Video(scenes, width=1024, height=576, fps=30, background="#07090B", audio=())` | Khai báo chuỗi cảnh. Kích thước đầu ra chẵn. `audio` là dãy AudioCue. |
| `Scene(name, seconds, paint, transition=None, still=None)` | `paint(im, f)` vẽ vào ảnh RGB. `still` tính theo giây trong cảnh và dùng cho storyboard. |
| `Frame` | `f.t` là giây trong cảnh, `f.time` là giây toàn video, `f.progress` chạy 0–1. `f.index` là frame toàn video, `f.local_index` là frame trong cảnh. Còn có `fps`, `width`, `height`, `scene_frames`. |
| `Transition(kind="crossfade", seconds=.35, ease="smooth", color="#000000", mode="freeze")` | Gắn ở cảnh tiếp theo. Hỗ trợ `crossfade`, `dip`, `slide`, `wipe`, `iris`, `push`, `match_zoom`, `glitch` và custom registry; mode `freeze` hoặc `overlap`. |
| `layers(background, art, lettering)` | Ghép các hàm vẽ theo thứ tự từ dưới lên. |
| `video.frame(index)` / `video.stills()` | Ảnh RGB đúng kích thước xuất, hoặc cặp chỉ số frame và caption đại diện từng cảnh. |

Mỗi cảnh được làm tròn sang số frame gần nhất. Chuyển cảnh dùng đoạn đầu của cảnh nhận, với hình cuối của cảnh trước giữ nguyên trong lúc trộn. Cách này giữ tổng thời lượng theo tổng các cảnh đã làm tròn. Muốn phong cách phim cắt cảnh tức thời thì bỏ tham số `transition`. Một preset chỉ là hàm vẽ và có thể xếp cùng bất kỳ lớp nào.

### Nền và đạo cụ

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

### Chữ và hiệu ứng

| API | Cách dùng |
| --- | --- |
| `draw.text(im, x, y, value, size=36, c=..., style="regular", align="center", amount=1, glow=False, tracking=0, focus=1)` | Một dòng. `value` là chuỗi hoặc dãy cặp `(text, color)`. `style` nhận `regular`, `bold`, `sans` hoặc đường dẫn font TTF. `align` nhận `left`, `center`, `right`. Khoảng cách dấu câu do nội dung quyết định. |
| `draw.say(im, t, start, x, y, value, size=36, duration=.32, ...)` | Chữ hiện và giảm blur trong `duration` giây. Dùng một lệnh cho mỗi dòng. |
| `tween(t, start, end, before=0, after=1, ease="smooth")` | Nội suy số, tọa độ tuple hoặc màu RGB. Nếu `start==end`, đổi giá trị ngay tại mốc. |
| `Track(Key(time, value, ease), ...)(t)` | Chuỗi keyframe. Dùng easing ở key đầu của mỗi đoạn. Có `linear`, `smooth`, `in`, `out`, `in_out`, `back`, `bounce`, `elastic`, `spring`. |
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

### Xuất và kiểm tra

| API | Kết quả |
| --- | --- |
| `render(video, path, crf=18, audio=None, progress=None)` | MP4 H.264 yuv420p. Callback tiến độ nhận `(đã_xong, tổng)`. |
| `save_frame(video, index, path)` | Một PNG. |
| `storyboard(video, path, columns=3, tile_width=360)` | PNG gồm các frame gốc đại diện cho mỗi cảnh. |
| `verify(video, path, audio=False)` | Metadata đối chiếu với timeline và kết quả giải mã toàn bộ. |

### rig, appearance, actions và anchor

Import trực tiếp từ `motionkit2d`:

| API | Quy ước |
| --- | --- |
| `Appearance(skin=..., shirt=..., trousers=..., hair=..., hairstyle='short', torso=1, legs=1, head=1)` | Màu, kiểu tóc `short/long/none/curly/bangs/bun/ponytail`, tỉ lệ hình thể dương; các option outfit/accessories/view xem API guide. |
| `Pose(joints)` | Bản đồ điểm local. `pose.blend(other, amount)` nội suy mọi joint. |
| `stand(appearance=None)`, `walk(t, appearance=None, stride=22, period=.8)` | Pose thuần, lấy mẫu lại bất kỳ thời gian. |
| `reach(pose, point, side='right', bend=1)` | IK cánh tay hai đoạn 39 pixel; đích trong tầm 78 pixel tính từ vai. |
| `sit(appearance=None)` | Hạ hông 18 pixel, đầu gối ra trước, bàn chân vẫn trên sàn. |
| `pose_transition(t, start, end, before, after, ease='smooth')` | Giữ pose trước/sau ngoài khoảng; blend liên tục bên trong. |
| `Character(appearance=None, pose=None, transform=Transform())` | `pose` và `transform` nhận giá trị hoặc callable `(t)`. |
| `Transform(x=0,y=0,scale=1,rotation=0,flip=False)` | Local → scene: lật x, scale, xoay CCW, dịch. `point((x,y))`, `vector((x,y))`. |
| `entity.local_anchor(name,t)` / `entity.anchor(name,t)` | Điểm local sau pose / điểm trong scene sau toàn bộ transform. |
| `entity.world_transform(t)` / `entity.draw(im,t)` | Lấy transform / vẽ ở thời gian t. |

Rig có `head`, `hip`, `feet`, `shoulder_left/right`, `elbow_left/right`,
`hand_left/right`, `knee_left/right`, `foot_left/right`. Gốc của Character là
`feet=(0,0)` trên sàn; pose và ảnh dùng cùng tọa độ.

### Tạo nhân vật mới

```python
from motionkit2d import Appearance, Character, Transform, walk
look = Appearance(shirt='#8D718E', trousers='#263A50', hairstyle='long', head=.95)
student = Character(look, pose=lambda t: walk(t, look),
                    transform=lambda t: Transform(100+40*t, 450, .9))
# Trong paint(im,f): student.draw(im,f.t)
hand_in_scene = student.anchor('hand_right', .5)
```

### School registry và đạo cụ riêng

`catalog.get(name)` trả `Asset`; `catalog.describe()` trả dữ liệu JSON-compatible
gồm package, kích thước gốc, anchors, defaults và usage. CLI: `python -m motionkit2d --catalog`.
`Registry()` tạo registry riêng; `catalog.register(asset)` mở rộng registry mặc định.
Không cho ghi đè tên đã có. Đơn vị size/anchor là design pixel local, gốc trên trái.

| Asset | Size | Anchors | Parameters |
| --- | --- | --- | --- |
| `school.chair` | 84×146 | seat=(42,68), feet=(42,146) | wood, metal |
| `school.backpack` | 50×76 | handle=(25,6), bottom=(25,73) | color, pocket |
| `school.board` | 360×140 | center=(180,70) | color, frame |

```python
from motionkit2d import Asset, Prop, Transform, catalog, draw
def paint_book(im, color):
    draw.rect(draw.draw(im), 0, 0, 42, 30, 3, color)
catalog.register(Asset('my_project.book', (42,30), {'grip':(4,15)},
                       paint_book, {'color':'#C77564'}, 'Sổ tay'))
book = Prop(catalog.get('my_project.book'), transform=Transform(230,320), color='#738C9E')
# book.draw(im,f.t); book.anchor('grip',f.t)
```

### Gắn và thả

```python
from motionkit2d import Attachment, Prop, Transform, catalog
bag = Attachment(Prop(catalog.get('school.backpack'), transform=Transform(scale=.65)),
                 'handle', student, 'hand_right', start=0, release=3.5)
# Vẽ bag.draw(im,f.t), tra bag.anchor('handle',f.t).
```

Trong `[start, release)`, child anchor trùng target anchor; scale/rotation/flip
của child được hiểu tương đối với target. Translation của child không ảnh hưởng
trong lúc gắn. Trước start, child giữ transform độc lập. Từ release trở đi, giữ
nguyên transform tại chính thời điểm release, kể cả hướng và scale. `release=None`
giữ mãi. Không lưu trạng thái qua frame. Attachment có thể làm target cho attachment
khác nhưng người viết phải tránh vòng tham chiếu. Anchor local của prop là cố định.

Để đặt balô lên ghế, đưa bàn tay tới `seat - offset(handle→bottom)` rồi thả.
Xem phép tính và choreography thực tế trong `examples/classroom.py`.

### cue và audio đồng bộ

`Cues(**times)` giữ các mốc giây có tên; `cues['name']` và `cues.at('name', offset)`
trả giây. Đổi định nghĩa cue rồi tạo lại choreography để cập nhật các consumer.
Cue trong scene dùng thời gian local; AudioCue dùng thời gian toàn video. Với nhiều
scene, cộng `video.starts[slot]/fps` vào cue local để đặt audio.

```python
from motionkit2d import AudioCue, Cues, Scene, Video, tween
cues = Cues(release=3.5)
def paint(im, f):
    # Cùng cue điều khiển kết thúc đưa tay và bắt đầu rút tay.
    placement = tween(f.t, cues.at('release',-.7), cues['release'])
    withdrawal = tween(f.t, cues['release'], cues.at('release',.6))
    # Dùng placement/withdrawal để blend pose rồi vẽ.
VIDEO = Video([Scene('Cảnh', 6, paint)],
              audio=[AudioCue('examples/release.wav', cues['release'], .55)])
```

`AudioCue(path,start=0,volume=1)` chấp nhận nhiều nguồn chồng nhau. Mỗi nguồn
được resample 48 kHz, gain riêng, delay theo sample, amix không normalize, pad/cắt
đúng thời lượng video, encode AAC. Không loop; clip dài bị cắt. `render(...,audio=path)`
và `--audio` thêm một nguồn ở giây 0, dùng được cùng `Video.audio`. Không tự hạn chế
tổng gain. Audio nén có thể có pre-echo rất nhỏ; test so RMS trong cửa sổ cách biên.

### overlap chuyển động và số frame

`Transition(..., mode='freeze')` là hành vi cũ mô tả phía trên: tổng `sum(N_i)`.
Với `mode='overlap'`, số frame chồng `M_i=round(seconds*fps)` được trừ khỏi tổng:
`N_total=sum(N_i)-sum(M_i của transition overlap)`. Các transition freeze không trừ.
Python `round` được áp dụng độc lập cho từng cảnh và transition.

Ví dụ hai cảnh 10 frame, overlap 4 frame: starts=(0,6), tổng 16 frame. Output
6..9 lấy cảnh trước local 6..9 và cảnh đến local 0..3. Hệ số blend `k/(M-1)`:
đầu đoạn là 0, cuối đoạn là 1, áp easing đã chọn. Frame 10 lấy cảnh đến local 4;
frame 15 là cảnh đến local 9. `Frame.index/time` của cả hai painter là thời gian
toàn video thực, `local_index/t` là riêng từng cảnh.

Mỗi overlap cần ít nhất 2 frame, phải vừa cả hai cảnh. Các vùng transition phải
không tạo chồng ba cảnh; cấu hình không hợp lệ báo ValueError. Test kiểm tra cả
crossfade, dip và slide. `stills()` vẫn chọn một frame cho mỗi Scene;
dùng `frame_strip` để xuất storyboard nhiều mốc trong cùng Scene.

### layout, text và dải frame

- `Layout(width,height,margin=.06)`: `canvas`, `safe` là Rect.
- `layout.anchor(u,v,safe=True)`: tọa độ tương đối trong safe rect hoặc canvas.
- `Rect(x,y,width,height).anchor(u,v)` và `.contains((x,y))`.
- `text_block(value,width,height,size=32,min_size=12,style='sans')` trả TextBlock:
  `lines`, `size`, `line_height`, `width`, `height`. Đo bằng font render thực; NFC,
  giữ newline, wrap theo từ; từ quá dài tách theo ký tự sau chuẩn hóa.
- Text overflow: giảm từng cỡ chữ tới min_size, vẫn không vừa thì ValueError.
  `block.draw(im,x,y,color=...,style='sans')` neo góc trên trái; dùng cùng style
  lúc đo và vẽ. Không hỗ trợ rich text trong TextBlock; `draw.text` vẫn có.
- `frame_strip(video,indices,path,columns=5,tile_width=240)` xuất PNG có caption.
  CLI `--strip START:STOP` xuất các frame liên tiếp, STOP không bao gồm.

Mốc thả mặc định ở 3.5s × 24 fps = frame 84. Nếu cue không nằm đúng trên lưới
frame, transform đóng băng tại thời gian cue, frame quan sát đầu tiên sau thả là
`ceil(cue*fps)`. Dải nghiệm thu mặc định là frame 79..90 cho cả hai biến thể.
