# MotionKit2D 1.x API guide

## Public API contract

- Import từ `motionkit2d` hoặc module cụ thể. Giữ các đường import cũ của v0.3/v0.4.
- Design pixels, gốc trái trên, giây, rotation CCW, scale >0. Raster API dùng `draw.S=2`.
- Tất cả motion/particle/physics sampling là hàm của t; đọc frame ngược/ngẫu nhiên
  không được làm đổi kết quả. Physics bounce replay bước cố định từ trạng thái đầu.
- Scene callbacks vẫn là escape hatch. SceneGraph là optional, không yêu cầu chuyển
  project cũ. Painter/text local raster bị cắt tại viewport trước transform;
  Character/Prop/Attachment được vẽ trực tiếp bằng transform cuối.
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
python -m motionkit2d examples/roadmap.py --backend cpu --encoder cpu --workers 2
python -m motionkit2d examples/roadmap.py --quality --qc-video output/roadmap.mp4 --output output/qc.json
python -m unittest discover -s tests -v
python -m build --wheel --no-isolation
python tools/package_release.py
```

`--quality`: exit 0 PASS, 1 FAIL, 2 INCOMPLETE. Findings và coverage là dữ liệu nghiệm
thu kỹ thuật; cảnh đen/cut có chủ ý vẫn có thể bị heuristic báo lỗi. Chưa có bounds
hoặc graph không thể kiểm thì không đánh PASS cho kiểm đó. QC không thay creative review.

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
chưa có speech recognition/forced alignment. Karaoke mặc định chia thời gian hold.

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
