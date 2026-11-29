# MotionKit2D 0.4.0 — API dàn dựng bổ sung

Tài liệu lịch sử v0.4. Bản hiện tại và trạng thái roadmap mới: [V1.md](V1.md).

Bản nâng cấp dựa trên đề xuất người dùng ngày 2026-11-30. API v0.3 và các module
cũ tiếp tục tồn tại. Số phiên bản là **0.4.0**, không phải tuyên bố đã đạt toàn bộ
roadmap v1.0. Các tầng v0.5–v0.9 có implementation ban đầu để dùng và kiểm thử.

## Năng lực đã triển khai

| Tầng | API / hành vi thực tế |
|---|---|
| Character Builder | `CharacterBuilder`, `with_appearance`, `build`; 7 kiểu tóc, shirt/jacket/hoodie/dress, head round/oval/square, build, front/profile/back, open/fist/point/hold, glasses/headphones/hat/watch |
| Expression | `Face`: neutral/happy/sad/anxious/angry/surprised/laugh/cry; intensity, gaze, blink, tears; `expression_transition` nội suy liên tục các thông số mặt |
| Action | 34 clip procedural; `Action(name, speed, intensity)`; `Character.perform(body=..., arms=..., head=..., face=..., gaze=...)` ghép nhóm khớp |
| Prop | 18 registry assets: 3 school cũ + phone/tablet/laptop/bed/table/sofa/window/book/cup/bottle/gift/letter/flower/mirror/chat; anchor có nghĩa, defaults/override thống nhất |
| Scene graph | `Node`, `SceneGraph`: hierarchy, transform, opacity/visible lấy mẫu theo t, z-order, local polygon clip, effect chain; `bind(id)` dùng anchor qua transform cha |
| Camera | `Camera2D`: pan/zoom/follow/focus_on/shake/impulse/dolly/frame_subjects/parallax, chuyển đổi world/screen hai chiều; HUD root `screen_space=True` |
| Environment | Bedroom/Cafe/Study/Park/LivingRoom/Street; anchor, prop, walk region, lighting metadata, background/foreground; `Character.move_to`, `sit_on` |
| Composition | `SafeZone` bốn cạnh bất đối xứng theo tỉ lệ; `fit`, `arrange`, `composition`, AABB overlap |
| Animation | back/bounce/elastic/spring easing; `EffectRegistry`, `chain`, blur/shake/pulse/chromatic/vignette |
| Transition | crossfade/dip/slide cũ + wipe/iris/push/match_zoom/glitch; `register_transition`; endpoint đúng hai ảnh |
| Typography | `AnimatedText`: fade/typewriter/word/karaoke/kinetic_slam/ghost_echo, stroke; NFC + wrap/shrink; `draw.register_font`, reading-time, subtitle timing |
| Audio | `AudioCue`: trim/source_offset, loop, fade, piecewise linear gain envelope, bgm/sfx/voice, ducking BGM trong cửa sổ voice; FFmpeg mix |
| Analysis | `analyze_audio`, `analyze_samples`, `BeatMap`: waveform RMS, peak, clipping, onset beat estimate/BPM, nearest beat/phase |
| Manifest | `compile_episode`, `load_manifest`, CLI nhận `.json`; preset_ref, property tracks, environment, camera, action, effect, attachment, audio; reject unknown keys/duplicate JSON keys/NaN/invalid reference |
| Project catalog | `PresetLibrary`: đọc catalog category/presets, giữ capability lịch sử, adapter callback rõ ràng theo category |
| QC | `quality`: bounds/safe-zone, reading-time, text AABB overlap, frame đen/flash/pixel jump, attachment drift, clipping mọi kênh, glyph cmap (optional fonttools) |

## Ví dụ Python

```python
from motionkit2d import *

actor = CharacterBuilder(hairstyle='bun', outfit='jacket', view='front').build(
    transform=lambda t: Transform(180 + 30*t, 300, .85))
actor.perform(body='walk', arms='texting', head='nod',
    face=expression_transition('anxious', 'happy', duration=.5, start=1))
phone = Attachment(
    Prop(catalog.get('electronics.phone'), transform=Transform(scale=.17)),
    'grip', actor, 'hand_right')
graph = SceneGraph([
    *Bedroom(width=640, height=360).nodes(),
    Node('actor', actor, z_index=20),
    Node('phone', phone, z_index=21),
    Node('title', AnimatedText('Chào ngày mới', x=30, y=20,
        width=580, height=70, size=28), screen_space=True),
], camera=lambda t: Camera2D(320+5*t, 180))
VIDEO = Video([Scene('Một cảnh', 3, graph)], width=640, height=360, fps=24)
```

`Action` chỉ mô tả động tác tại chỗ. Quãng đường đi là transform/Track riêng;
`walk_away` quay mặt sau, `turn` xoay silhouette theo thời gian. Social/object
clips là gesture; contact, vị trí người kia, thời điểm thả/trao vật phải cấu hình
bằng IK/Attachment/transform. Không có planner tự hoàn tất một cái ôm hay cú ném.

Mọi action trong `action_names()`:

```
stand walk breathe blink idle look_around run turn step_back walk_away
lie_down lean kneel crouch wave point nod shake_head cry laugh tremble sigh
texting scroll phone_call check_phone hug handshake hold_hands push_away
pick_up put_down drink throw
```

## Scene graph và camera

`Node.transform` là local so với parent. Character/Prop/Attachment vẫn giữ
intrinsic transform cũ; graph compose hai transform. `graph.bind('actor')`
trả adapter anchor chứa cả transform cha, dùng làm target của `Attachment`.
Không gắn parent là object; dùng ID chuỗi. Parent có thể khai báo sau con khi
truyền danh sách vào constructor. Không cho cycle hoặc ID trùng.

Các sibling sort theo `z_index` ổn định; một group composited trước khi áp opacity,
nên vùng hai con giao nhau không bị áp opacity nhiều lần. Camera tác động lên
world roots; screen roots luôn vẽ sau world và con kế thừa screen-space.

Clip dùng tọa độ local của node; effects chạy sau clip trên raster đã biến đổi,
trước group opacity. Blur có thể lan ra ngoài clip. Callback painter và AnimatedText
được vẽ vào local viewport raster rồi transform; nội dung âm tọa độ hoặc nằm ngoài
viewport raster có thể bị cắt trước transform. Character/Prop/Attachment được vẽ
trực tiếp bằng transform cuối nên không có giới hạn local viewport đó.

`world_bounds` tự suy ra Character theo pose, Prop/Attachment theo size, AnimatedText
theo khung text; bounds khai báo trên Node được hiểu là bounds trong hệ node,
không tự cộng intrinsic transform. Custom painter cần khai báo bounds. Bounds
là AABB bảo thủ, không xét pixel mask hoặc hình dạng glyph.

Camera là giá trị immutable: `pan`, `zoom`, `follow`, ... trả camera mới.
Để chuyển động dùng `camera=lambda t: ...`. `follow` giữ đúng tâm target tại t,
không có smoothing phụ thuộc lịch sử. `parallax(depth)` trả camera với độ dịch
tâm nhân depth; dùng riêng cho layer khi cần nhiều độ sâu.

## JSON runtime contract

Mẫu chạy được: [examples/episode.json](examples/episode.json). Schema runtime
engine dùng `schema_version: 1` (số nguyên).

```json
{
  "schema_version": 1,
  "video": {"width": 640, "height": 360, "fps": 24},
  "scenes": [{
    "name": "Chào", "seconds": 3,
    "nodes": [{
      "id": "actor", "type": "character",
      "appearance": {"hairstyle": "curly", "outfit": "hoodie"},
      "perform": {"body": "walk", "arms": "wave"},
      "transform": {"x": {"keys": [
        {"time": 0, "value": 180}, {"time": 3, "value": 380}
      ]}, "y": 300, "scale": 0.85}
    }]
  }]
}
```

- Root fields: schema_version/video/scenes/audio/presets.
- Scene fields: name/seconds/transition/still/nodes/camera/environment.
- Node types: group/character/prop/text. Shared fields:
  id/transform/visible/opacity/z_index/parent/bounds/clip/screen_space/effects.
- Appearance, Face, Transform, Camera2D, AnimatedText và AudioCue nhận các tên
  dataclass field tương ứng; `perform` nhận body/arms/head (name hoặc Action
  object config), gaze. Animation theo scene-local seconds.
- Numeric/tuple transform/camera/face properties nhận `{ "keys": [{"time":0,
  "value":100,"ease":"smooth"}, ...] }`. Unknown easing/key order bị reject.
  Track được kiểm giá trị tại t=0 và tiếp tục kiểm khi lấy mẫu; không phải static
  proof toàn bộ miền thời gian.
- Prop có asset/parameters. `attach` nhận target/anchor/child_anchor/start/release;
  chỉ dùng trên root world-space prop. Transform prop trở thành transform tương
  đối khi cầm; trước start là transform độc lập như API Attachment cũ. Target có
  thể là node con, phải là drawable world-space độc lập (không phải attachment).
- Text có `text` là AnimatedText config. `effects` là danh sách
  `{ "name":"blur", "parameters":{"radius":2} }`.
- `presets` là map tên → node config, `preset_ref` dùng shallow override. Không
  tự merge sâu hoặc import code. Dữ liệu không chọn Python module/class.
- Audio path tương đối được resolve theo thư mục JSON. `duration` là độ dài đoạn
  nguồn được trim; nếu loop=true đoạn đó lặp đến hết phần video còn lại.

Schema NEON trong `projects/love_psychology/templates/episode_schema.json` dùng
`schema_version: "1.0"` và các field sáng tác khác. Compiler báo lỗi khi nhận nó;
không giả render mô tả staging như tọa độ thật. 5 catalog có 41 preset thật trong
thư mục project bị Git ignore. Giữ nguyên chúng; `PresetLibrary` giúp project đọc
dữ liệu và đăng ký adapter, không đổi nhãn 12/28/1 lịch sử thành kết quả nghiệm thu.

```python
library = PresetLibrary().load_catalog('path/to/characters/catalog.json')
library.register_adapter('characters', lambda p:
    CharacterBuilder(**p['params'].get('appearance', {})).build())
actor = library.resolve('actor.neutral_short')
```

Callback trên chỉ là ví dụ cho appearance preset; preset hành động cần adapter
riêng kiểm ID/params. `library.describe()` phân biệt historical_capability với
adapter_registered. Compiler engine nhận kết quả adapter đã chuyển thành node
config/đối tượng phù hợp, không tự áp luật sáng tác của kênh.

## Audio và QC

```python
cue = AudioCue('music.wav', volume=.4, kind='bgm', source_offset=2,
    duration=4, loop=True, fade_in=.3, fade_out=.5,
    envelope=((0, 1), (3, .8)), ducking=.25)
beats = analyze_audio('music.wav')['beats']
time_on_beat = beats.nearest(1.1)
```

Ducking dùng cửa sổ cue `kind='voice'`, áp một lần ngay cả khi nhiều voice chồng
nhau; không phải phân tích giọng nói/sidechain theo waveform. Fade/envelope lấy
theo local time trước delay. Mixer giữ gain (`normalize=0`). Nguồn chưa có file
thì chưa render được. Beat/BPM là heuristic energy-onset; nhạc syncopated hoặc
ít transient có thể cho beat sai/không có BPM. Subtitles timing dựa tốc độ đọc,
karaoke chia đều theo hold; chưa có forced alignment với lời thoại.

```python
from motionkit2d.quality import validate_graph, validate_frames, validate_audio
issues = validate_graph(graph, 640, 360, times=(0, 1, 2))
issues += validate_frames((VIDEO.frame(i) for i in range(VIDEO.frame_count)), fps=24)
report = [item.as_dict() for item in issues]
```

Frame checks cần frame liên tiếp; cut chủ ý/khung đen chủ ý có thể bị báo warning.
Đây là heuristic debug, không phải kiểm định an toàn flash hoặc thẩm định nghệ thuật.
`validate_glyphs` cần `[quality]`; thiếu fonttools trả NOT TESTED.
`validate_audio` kiểm clipping trên PCM decode mọi kênh, không downmix làm triệt
tiêu peak; chưa có true-peak oversampling hoặc EBU R128/LUFS.

## Giới hạn còn lại theo roadmap

- Chưa có clothing/accessory mesh, bàn tay ngón chi tiết, mouth viseme/lip-sync;
  view front/profile/back và social gestures vẫn là procedural rig đơn giản.
- Environment có metadata và asset placement cơ bản; lighting không phải light
  solver, walk_regions không tự pathfind, không có collision avoidance/constraint solver.
- Chưa có shape morph thực, particle emitter vật lý, spring constraint/collision,
  generic warp/mask animation; effect registry cho phép bổ sung.
- Chưa có TTS provider, forced alignment, BPM model chuyên dụng, LUFS mastering.
- Chưa có adapter chạy trọn 41 preset NEON hoặc biên dịch ngôn ngữ staging thành
  choreography. Engine không nhúng các concept tâm lý vào API.
- Chưa có benchmark chuẩn nhiều máy hoặc cam kết ổn định v1.0. GPU native cũ vẫn
  dùng được; graph/effect/text mới dùng Pillow. GPU renderer upload fallback CPU
  khi gặp transition mới/custom hoặc easing overshoot trong transition.

## Chạy và nghiệm thu

PowerShell từ repo:

```powershell
python -m pip install -e ".[gpu,quality]"
python -m unittest discover -s tests -v
python -m motionkit2d examples/episode.json --backend cpu --encoder cpu --workers 2
python -m motionkit2d examples/director.py --storyboard
python -m motionkit2d examples/episode.json --verify
python -m build --wheel --no-isolation
# Dùng interpreter đã cài wheel, không đặt PYTHONPATH=src:
.\.venv-v04\Scripts\python.exe tools\acceptance_v04.py
```

Bằng chứng chạy thật và trạng thái kiểm tra xem [acceptance_v04.md](acceptance_v04.md).
