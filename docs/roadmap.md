# Kế hoạch Codex cải thiện MotionKit2D

Ngày lập: 02/12/2026  
Cơ sở đánh giá: gói PyPI 1.0.2 và mã nguồn tham chiếu 8564687fc5ed9443bc1914b8127d230923e743df.  
Mục đích: tài liệu giao việc để Codex triển khai trong repository motionkit2d.

## Trạng thái triển khai trên nhánh feature/scene-graph-rendering

| Mốc | Trạng thái | Bằng chứng / giới hạn |
| --- | --- | --- |
| M0 | DONE | Wheel 1.0.2 chạy 62 test PASS trên Windows 11 / Python 3.12.4; log, wheel hash và ca clipping x=150 dịch -100 ở `verification/baseline.txt`. `tools/benchmark.py --mode compat` chạy cùng workload trên wheel cũ và RC5: camera/clip, cây group sâu, text/blur/particles có hash trùng, transition với audio full decode; graph 320×180 và ma trận 720p/1080p có timing thô trong `verification/benchmark.json`. Không có baseline cũ 100/1.000 node ở độ phân giải lớn vì chi phí chạy cao; phạm vi này được ghi rõ, không nội suy kết quả. |
| M1 | DONE | Ca x=150 dịch -100, tọa độ âm, parent, camera pan/zoom/rotation, flip, scale, clip, HUD và mutable node đã có regression. Callback Pillow trực tiếp có `painter_mode='legacy'` explicit, giữ ảnh viewport và giới hạn clipping cũ được ghi trong guide. Character/Prop/Attachment và demo hiện có qua acceptance. |
| M2 | DONE | Render dựng bảng children một lần mỗi frame, validate topology O(n), tính transform theo cây; leaf và group opacity/clip có bounds đáng tin chỉ compositing vùng hiển thị. Painter/effect thiếu bounds chắc chắn dùng surface toàn khung để giữ blur/shadow. Test ảnh group crop so full surface giống từng byte, blur không bị cắt, Node mutable và hai video dùng chung graph với viewport/camera khác nhau đều PASS. Benchmark 320×180 với 10/100/1.000 node cùng SHA-256 trước/sau: median 1.000 node 7,48s → 0,086s trên RC5; workload group sâu cũng có baseline cùng máy. Không dùng cache cross-frame. |
| M3 | DONE | `Video.frame(backend='gpu')`, save_frame/storyboard/strip, preview, CLI và export dùng backend đã chọn; custom transition lấy hai source frame từ GPU. `SceneGraph(gpu_native=True)` vẽ Character/Prop native khi frame đủ capability; text/sprite có clip, group opacity, effect và callback Pillow dùng CPU raster/upload được báo bằng `gpu_native_scene_paints`, `gpu_raster_scene_uploads`, `gpu_scene_fallback`. Demo tích hợp có chữ Việt, sprite xoay/lật, clip, group opacity, camera: GPU Intel thật so CPU mean RGB error <2; preview GPU trùng frame GPU, MP4 GPU full decode PASS. Các GPU/driver khác được CI SKIP khi không khả dụng. |
| M4 | DONE | Preview bind loopback không gọi reverse DNS, worker process, play/seek/chọn scene, bounds và anchor overlay, hiển thị backend/kích thước/tốc độ render/cache; theo dõi PREVIEW_ASSETS và module Python import nội bộ, reload và giữ last-good frame khi syntax error. Chromium 140 trên Windows thao tác thật PASS qua `tools/preview_browser_smoke.py`; HTTP smoke và ca 429 PASS trên Windows/Ubuntu/macOS với Python 3.10/3.12 trong [CI](https://github.com/dangminhtai/motionkit2d/actions/runs/46909933711). Queue render giới hạn 2 request, cache tối đa 64 MiB. Browser GUI chỉ được xác minh trên Windows; CI HTTP test dùng executor thread để kiểm route độc lập với process startup. |
| M5 | DONE | `Choreography` có approach, pick_up, hand_over, place/release ballistic và một drawable cho prop; kiểm tiếp xúc tối đa 1 design pixel tại từng frame giữ vật trong ba scene ví dụ, handoff/release liên tục, sampling xuôi/ngược/ngẫu nhiên. Handoff với parent rotation/scale/flip giữ transform ban đầu; release nhận velocity world của parent đang chuyển động. `Attachment(preserve_world=True)` giữ định hướng world tại sự kiện khi dùng trực tiếp. |
| M6 | DONE | `WordTiming` giữ nhãn nguồn; karaoke dùng timestamp thật với kiểm tra từng frame, cue offset, silence, dấu câu và Unicode. Mẫu tiếng Việt `verification/speech_vi.mp3` có WordBoundary TTS trong `verification/speech_vi.json`: transcript, thứ tự mốc, duration và khoảng speech được kiểm tra; đây là mốc provider, không phải nhãn âm vị do người nghe hiệu đính. Whisper `medium` chạy offline trên mẫu, trả ba từ 0–0,50 / 0,50–0,70 / 0,70–0,96s; `base` từ chối do nhận dạng khác transcript. Chất lượng alignment chỉ được đo trên mẫu này, không cam kết sai số một frame cho ASR. |
| M7 | DONE | `Video(alpha=True)`, PNG sequence RGBA, WebM VP9 alpha được decode và so alpha từng frame; crossfade RGBA dùng premultiplied compositing, group opacity/clip và audio Opus được kiểm. Test mẫu WebM alpha có audio PASS trên Windows, Ubuntu, macOS với Python 3.10/3.12 trong CI; kết quả này áp dụng cho profile VP9/Opus đã chạy, không khẳng định mọi encoder khác. MP4 mặc định và atomic output vẫn có regression. |
| M8 | DONE | Benchmark `--mode matrix` đo 720p/1080p với 10/100/1.000 node và text tiếng Việt, 3 lượt + startup/RSS tại `verification/benchmark.json`; video 60 giây/1.440 frame ghi cả peak RSS quan sát bằng psutil 6.0.0 mỗi 10 ms. Baseline 1.0.2 cùng máy cho 10 node 720p/1080p và text có hash trùng; baseline độ phân giải lớn 100/1.000 node không có. Export 72 frame và video dài full decode PASS. Wheel 1.1.0rc5 cài riêng chạy acceptance mở rộng: 99 test, preflight/QC/audio signal PASS; wheel/sdist/Twine/distribution gate PASS. [CI](https://github.com/dangminhtai/motionkit2d/actions/runs/46909933711) build và 6/6 job portable PASS. RC ở draft PR, chưa publish theo phạm vi kế hoạch. |

## 1. Mục tiêu và cách thực hiện

Khắc phục tám vấn đề đã xác định: clipping sai, chi phí scene graph cao, đường CPU/GPU rời nhau, tương tác nhân vật thủ công, thiếu live preview, timing lời nói hạn chế, ít định dạng xuất và bằng chứng hiệu năng còn hẹp.

Thực hiện từng milestone có thể review và nghiệm thu riêng. Đợt đầu ưu tiên M0–M2 để ổn định nền tảng render; sau đó tiếp tục theo các phụ thuộc trong bảng. Đây là kế hoạch triển khai, chưa phải báo cáo các thay đổi đã hoàn thành.

Yêu cầu chung dành cho Codex:

- Đọc AGENTS.md áp dụng cho repository và từng thư mục sẽ sửa. Kiểm tra branch, commit, trạng thái working tree; giữ nguyên công việc đang có của người dùng.
- Đối chiếu mã nguồn hiện tại với cơ sở đánh giá. Nếu một lỗi đã được sửa, xác minh bằng ca hồi quy rồi đánh dấu hoàn thành; không viết lại phần đang đúng.
- Giữ tương thích với API và ví dụ 1.x trong phạm vi có thể. API mới trong kế hoạch là đề xuất thiết kế, chưa phải API hiện có.
- Giữ kết quả deterministic: cùng project, cấu hình, backend và frame index phải cho cùng kết quả, kể cả khi tua ngược hoặc lấy frame không theo thứ tự.
- Mỗi thay đổi hành vi cần test đánh vào rủi ro thực tế. Không tạo test chỉ để kiểm tra implementation gọi đúng tên hàm.
- Mỗi milestone bàn giao mã, test cần thiết, ví dụ chạy được, tài liệu liên quan và báo cáo kiểm chứng. Cập nhật trạng thái trước khi sang phần phụ thuộc.
- Chia thay đổi theo commit/PR có phạm vi rõ. Kế hoạch này không bao gồm tự động publish PyPI, merge vào nhánh chính hay thay cấu hình dịch vụ bên ngoài.

## 2. Thứ tự và phụ thuộc

| Mốc | Ưu tiên | Kết quả phải đạt | Phụ thuộc |
| --- | --- | --- | --- |
| M0 | P0 | Baseline, ca tái hiện và môi trường kiểm chứng | Không |
| M1 | P0 | Sửa clipping bằng hợp đồng tọa độ rõ ràng | M0 |
| M2 | P1 | Scene graph duyệt hiệu quả, compositing theo vùng | M1 |
| M3 | P1 | CPU/GPU dùng chung đánh giá cảnh và cách gọi render | M1; tích hợp với M2 |
| M4 | P1 | Live preview, tua frame và reload project | M1; tích hợp backend từ M3 |
| M5 | P2 | Tiếp cận, nhặt, trao, đặt/thả đạo cụ | M1; dùng snapshot từ M2 |
| M6 | P2 | Subtitle/karaoke sử dụng timestamp thật | M0; timeline hiện có |
| M7 | P2 | Export profiles, RGBA, PNG sequence và video alpha | M2–M3 |
| M8 | P1 | Benchmark thực tế, kiểm wheel và release candidate | Bắt đầu từ M0, kết thúc sau các mốc được chọn |

M4, M5 và M6 có thể giao các nhánh độc lập sau khi hợp đồng render/timeline đã chốt. M1–M3 và M7 cùng đụng renderer nên cần một người phụ trách tích hợp; không giao nhiều tác nhân sửa cùng module đồng thời.

## 3. M0 — Chốt baseline và ca hồi quy

**Đọc trước:** scene_graph.py, draw.py, timeline.py, gpu.py, export.py, acceleration.py, rig.py, các test hiện có, tools/benchmark.py và tools/acceptance.py.

**Thực hiện:**

1. Ghi phiên bản package, commit, Python, OS, Pillow, NumPy, FFmpeg, GPU/encoder khả dụng.
2. Chạy bộ kiểm tra hiện có bằng package cài từ wheel trong môi trường sạch. Tách lỗi sẵn có khỏi lỗi do thay đổi mới.
3. Tạo ca hồi quy tối thiểu bên dưới và ghi lại kết quả trước sửa.
4. Tạo baseline trên các cảnh: nhiều node nhỏ; cây group sâu; camera/clip; chữ tiếng Việt/blur/particles; cảnh chuyển tiếp có audio.
5. Lưu cấu hình, seed, lệnh chạy và kết quả thô để đo lại cùng điều kiện.
6. Chốt sớm hợp đồng pixel buffer RGB/RGBA và straight/premultiplied alpha; M1–M3 phải có chỗ cho alpha dù tính năng xuất được triển khai ở M7.

**Ca tái hiện đã xác nhận trên 1.0.2:**

~~~python
from motionkit2d import Scene, SceneGraph, Node, Transform, Video, draw

def render_square(local_x, offset_x):
    def paint(image, frame):
        draw.rect(draw.draw(image), local_x, 40, 20, 20, 0, "#FFFFFF")

    graph = SceneGraph([
        Node("box", paint, transform=Transform(offset_x, 0))
    ])
    video = Video(
        [Scene("test", 1, graph)],
        width=100, height=100, fps=1, background="#000000"
    )
    return video.frame(0)

control = render_square(50, 0)
translated = render_square(150, -100)

assert control.getpixel((60, 50)) == (255, 255, 255)
assert translated.getpixel((60, 50)) == (255, 255, 255)
~~~

Assertion thứ hai thất bại trên 1.0.2: pixel thực tế đen. Ca thử dùng primitive draw.* của thư viện; không suy rộng thành mọi callback Pillow đều có thể sửa trong suốt. [S1]

**Nghiệm thu:** có baseline tái lập, test thất bại đúng nguyên nhân và danh sách kiểm tra nào chạy được/không chạy được. Báo cáo 62 test của bản cũ chỉ là bằng chứng lịch sử; phải chạy lại trên checkout thực tế. [S7]

## 4. M1 — Sửa clipping và làm rõ hợp đồng vẽ

**Vấn đề:** nhánh callback thông thường vẽ vào ảnh local có kích thước bằng viewport, rồi mới transform; phần ngoài ảnh local bị mất trước khi được đưa vào khung nhìn. [S1]

**Hướng xử lý:**

- Bổ sung hợp đồng Canvas/Renderable nội bộ với tọa độ local, transform, clip, bounds và local origin rõ ràng. Tận dụng GPUCanvas và các primitive hiện có, tránh tạo thêm một API vẽ trùng chức năng.
- Chuyển các primitive draw.* và drawable tích hợp sang đường hiểu transform, để biến đổi hình học trước khi raster vào viewport.
- Giữ chữ ký callback cũ khi có thể. Đường dùng các helper chính thức phải xử lý được ca hồi quy gốc; không thay test sang API mới rồi tuyên bố callback cũ đã hết lỗi.
- Với callback Pillow tùy ý có đọc pixel/filter/phụ thuộc image.size, giữ adapter legacy với giới hạn được ghi rõ. Cung cấp đường chuyển đổi sang sprite/Prop hoặc painter theo vùng có bounds và origin explicit.
- Bounds đơn thuần chưa đủ: painter phải thực sự hiểu origin khi vẽ trong một vùng local. Không cấp phát ảnh khổng lồ theo độ lớn tọa độ thế giới hoặc monkeypatch Pillow toàn cục để vượt test.
- Chọn adapter/capability trước khi chạy callback; không bắt mọi exception rồi tự chạy callback lần hai bằng backend khác.

Nếu cần snapshot graph để bảo đảm transform nhất quán, thực hiện phần tối thiểu tại mốc này và hoàn thiện tối ưu ở M2.

**Nghiệm thu:**

- Ca local x=150, node x=-100 hiển thị đúng tại x=50.
- Có test local âm, nested parent, camera pan/zoom/rotation, flip, scale, clip và HUD.
- So kết quả với hình tương đương đã biến đổi tọa độ trực tiếp; không lấy hình bị lỗi của bản cũ làm chuẩn.
- Character, Prop, attachment và những ví dụ hiện có không đổi vị trí ngoài dự kiến.
- Tài liệu nêu chính xác loại painter đã sửa và loại cần migration. Nếu ca hồi quy gốc chưa qua, M1 chưa được đánh dấu hoàn thành.

**Tệp trọng tâm:** scene_graph.py, draw.py, camera.py, rig.py; test hồi quy và một ví dụ cảnh rộng hơn viewport.

## 5. M2 — Tối ưu scene graph mà giữ đúng compositing

**Vấn đề:** _children() quét toàn graph theo từng node; world_transform() gọi validate lặp; mỗi node tạo ảnh tạm lớn bằng toàn khung. [S1]

**Thực hiện:**

1. Dựng snapshot tại mỗi lần đánh giá frame: validate topology một lần, tạo children_by_parent, giữ thứ tự ổn định khi z_index bằng nhau, tính world transform theo thứ tự cha trước con.
2. Dùng chung snapshot cho render, bounds và anchor. Không cache kết quả callable qua nhiều thời điểm khi chưa có cơ chế invalidation đáng tin.
3. Tôn trọng Node mutable và graph.nodes công khai: thay parent, z_index, transform hoặc nội dung giữa hai lần render phải có hiệu lực kể cả khi frame index không đổi.
4. Vẽ trực tiếp leaf đơn giản; chỉ tạo surface riêng khi cần group opacity/clip/effect.
5. Với surface riêng, dùng bounds của toàn subtree và phần nới cho stroke, blur, shadow. Thiếu bounds đáng tin thì fallback bảo thủ, không tự cull.
6. Nếu dùng pool/cache, có giới hạn byte, khóa theo nội dung/cấu hình và giải phóng tài nguyên. Không cache toàn video.

**Nghiệm thu:**

- Không còn quét toàn graph để tìm con cho từng node; đo số lần duyệt hoặc instrumentation cấu trúc thay cho test wall-clock dễ dao động.
- Đổi parent/z_index/transform/visible rồi render lại cùng index cho kết quả mới đúng; cycle/missing parent vẫn bị phát hiện.
- Group có hai hình chồng nhau và opacity 0,5 giữ đúng độ đậm vùng giao nhau; không áp opacity riêng mỗi child thay cho opacity của cả group.
- Culling không cắt shadow/blur; frame xáo trộn giống frame tuần tự trên cùng backend.
- Hai video dùng chung graph nhưng khác kích thước/camera không nhiễm cache.
- Có báo cáo trước/sau trên cùng máy. Nếu số đo không cải thiện hoặc có regression đáng kể vượt độ nhiễu của phép đo, phân tích và điều chỉnh trước khi chốt; không tự gán mục tiêu FPS thiếu căn cứ.

**Tệp trọng tâm:** scene_graph.py, visual_effects.py, layout.py, tools/benchmark.py.

## 6. M3 — Thống nhất đường CPU và GPU

**Vấn đề:** SceneGraph/Pillow vẫn raster CPU; native GPU cần gpu_paint riêng; preview dùng CPU; một số transition fallback có thể quay về painter CPU. [S2]

**Thực hiện:**

- Dùng hợp đồng Canvas từ M1 hoặc một biểu diễn cảnh chung để CPU/GPU cùng nhận geometry, transform, clip, opacity, text/sprite.
- Tạo một điểm lấy frame theo backend để PNG, storyboard, preview, QC và video export sử dụng cùng logic chọn renderer. Giữ hành vi mặc định cũ nếu chưa có lựa chọn backend explicit.
- Giữ paint/gpu_paint legacy với quy tắc ưu tiên rõ. Cảnh viết theo contract mới chỉ cần mô tả nội dung một lần.
- Khi transition chưa hỗ trợ GPU: render hai source frame bằng backend đã chọn, readback và composite CPU nếu cần. Không dựng lại scene bằng painter khác chỉ để thực hiện transition.
- Báo backend/encoder thực tế và lý do fallback. GPU extras tiếp tục tùy chọn; import và render CPU không cần ModernGL.
- Lập capability matrix theo thao tác. Tối ưu upload/readback dựa trên profile; zero-copy không phải điều kiện bắt buộc của đợt này.

**Nghiệm thu:**

- Một cảnh có chữ tiếng Việt, sprite xoay/lật, group opacity, clip và camera chạy qua CPU, GPU, preview và export.
- Test transition freeze/overlap, gồm một loại đang cần fallback.
- Kiểm vị trí/hình học và màu vùng bên trong bằng tolerance đã công bố; không đòi CPU/GPU giống từng byte ở biên antialias.
- Cùng backend/frame/cấu hình cho kết quả deterministic.
- Thiếu GPU/driver phải ghi SKIP hoặc INCOMPLETE cho phần GPU, không tính thành GPU PASS.

**Tệp trọng tâm:** timeline.py, gpu.py, draw.py, scene_graph.py, transitions.py, export.py, qc.py.

## 7. M4 — Live preview và reload project

**API/CLI đề xuất:** tùy chọn --preview, dùng renderer chung; giao diện trình duyệt cục bộ với play/pause, tua thời gian, tiến/lùi một frame, chọn scene và bật overlay bounds/anchors.

**Thực hiện:**

- Dùng HTTP server cục bộ, bind loopback; cung cấp metadata và frame render của project đã chọn.
- Reload Python/JSON và asset đã khai báo trong worker riêng. Syntax error hiển thị trên giao diện; giữ bản preview hợp lệ gần nhất và phục hồi khi sửa.
- Khi kéo timeline nhanh, bỏ yêu cầu cũ, ưu tiên index mới nhất; cache giới hạn byte và invalidation khi project/asset/config đổi.
- Hiển thị backend, độ phân giải preview và tốc độ thực tế. Preview giảm độ phân giải phải được ghi rõ.
- Đóng phiên phải dọn worker, server, file tạm và GPU context. Không tạo renderer thứ ba chỉ cho preview.

**Nghiệm thu:**

- Có smoke test giao diện và demo thao tác thật: mở, play, seek, sửa code, gây syntax error, sửa lại, đóng.
- Seek cùng index khớp ảnh do renderer tương ứng tạo ra.
- File thay đổi không trả cache cũ; hủy/tua nhanh không tạo hàng đợi vô hạn.
- Xác minh trên các OS được tuyên bố hỗ trợ; môi trường chưa kiểm chứng được ghi riêng.
- Mục tiêu là vòng chỉnh–xem ngắn hơn; không cam kết realtime cho mọi cảnh.

**Tệp trọng tâm:** __main__.py, module preview mới nếu cần, renderer chung, docs và demo.

## 8. M5 — Tương tác nhân vật và chuyển động sau release

**Phạm vi:** helper mức cao cho approach, pick_up, hand_over, place và release có quỹ đạo. Tên cuối cùng chốt sau khi rà API. Tái sử dụng MotionPath, reach/IK, anchor, Attachment, Ballistic và spring; không xây AI planner hoặc physics engine tổng quát. [S3]

**Thực hiện:**

- Người dùng cung cấp actor/prop/đích/anchor/thời gian; helper chuyển thành các track và ràng buộc deterministic.
- Approach có thể nối find_path khi được cung cấp obstacles và footprint, đồng thời cho phép đường đi chỉ định sẵn.
- Biểu diễn ownership của prop theo thời gian; tại handoff chỉ có một chủ sở hữu và một bản vẽ.
- Release với vật lý lấy world position và velocity tại đúng thời điểm thả, gồm ảnh hưởng parent transform nếu có. Giữ hành vi freeze mặc định cho API cũ.
- Chọn quỹ đạo giải tích hoặc bake/checkpoint có giới hạn cho trường hợp cần mô phỏng; sampling phải độc lập thứ tự frame.
- Với đích ngoài tầm với hoặc đường đi không tồn tại, trả lỗi có ngữ cảnh; không âm thầm kéo dài tay hoặc teleport vật.

**Nghiệm thu:**

- Ba demo chạy hoàn chỉnh: nhặt từ bàn; A trao cho B; đặt/thả xuống.
- Tay và anchor vật khớp trong giai đoạn tiếp xúc theo tolerance thiết kế được công bố, mục tiêu tối đa 1 design pixel.
- Hai phía của sự kiện handoff/release liên tục tại cùng thời điểm; không nhảy transform, đổi scale bất ngờ hoặc vẽ đôi.
- Ballistic nhận đúng điều kiện đầu; test sampling xuôi, ngược, ngẫu nhiên.
- Test parent transform, rotation, scale, flip; kiểm tiếp xúc qua các frame của demo, không chỉ ảnh đầu/cuối.

**Tệp trọng tâm:** rig.py, constraints.py, characters/actions.py, dynamics.py, compiler.py nếu mở rộng manifest.

## 9. M6 — Timestamp lời nói và đồng bộ subtitle/karaoke

**Phạm vi:** chuẩn hóa timing có nguồn gốc rõ, nhập timestamp người dùng/provider và adapter alignment tùy chọn. Không xây mô hình giọng nói mới; không gọi dịch vụ bên ngoài khi chưa có cấu hình.

**Thực hiện:**

- Định nghĩa cấu trúc segment/word gồm text, start, end, đơn vị giây và mốc thời gian local/global rõ ràng.
- Validate thời gian hữu hạn, thứ tự, duration và chính sách overlap. Chuẩn hóa Unicode NFC nhưng giữ dấu và dấu câu hiển thị.
- Dùng timestamp để điều khiển subtitle/karaoke. Giữ cách chia đều cũ dưới dạng estimated, không gắn nhãn timing chính xác.
- Đọc timestamp từ file hoặc kết quả TTS; thêm interface align(audio, transcript) và ít nhất một adapter có thể cấu hình, chọn sau khi kiểm tra tài liệu/khả năng chạy thực tế.
- Phân biệt subtitle cấp câu với timing cấp từ. Không suy ra timing từ chính xác chỉ bằng chia một câu thành các khoảng đều nhau.
- Core chạy offline; dependency/provider bổ sung là tùy chọn.

**Nghiệm thu:**

- Có mẫu tiếng Việt ngắn và timestamp tham chiếu được kiểm duyệt.
- Với timestamp đã biết, highlight chuyển đúng trong sai số tối đa một frame. Chất lượng do aligner dự đoán được đo riêng; không áp sai số một frame này như lời hứa nhận dạng giọng nói.
- Kiểm silence, punctuation, offset cue, timestamp thiếu/sai và ký tự có dấu.
- Có một lượt tích hợp audio thật với adapter đã chọn. Chỉ có mock thì đánh dấu protocol đã kiểm, chưa nghiệm thu alignment thực.
- Báo rõ phần provider không khả dụng, không tự thay bằng timestamp giả.

**Tệp trọng tâm:** typography.py, mixer.py, audio.py, audio_analysis.py và adapter mới khi cần.

## 10. M7 — Export profiles và alpha xuyên suốt

**Vấn đề:** export hiện giới hạn MP4/H.264/yuv420p; Video khởi tạo RGB và verify() mặc định kiểm H.264. [S4]

**Triển khai theo ba bước:**

1. Tách cấu hình output profile khỏi render cảnh: container, codec, pixel format, audio, alpha và ràng buộc kích thước. Giữ MP4 H.264 hiện tại làm mặc định.
2. Thêm pipeline RGBA CPU và PNG sequence trước: background trong suốt, compositing, transform, transition và resize đều giữ alpha.
3. Thêm ít nhất một định dạng video alpha có encoder/decoder kiểm chứng được, ưu tiên WebM VP9 alpha; ProRes 4444 là profile mở rộng khi môi trường hỗ trợ. GPU alpha triển khai sau khi đường CPU và contract đã ổn định.

**Chi tiết bắt buộc:**

- Quy định straight/premultiplied alpha rõ ràng để tránh viền đen, áp alpha hai lần hoặc sai màu.
- Không chỉ đổi cờ FFmpeg: alpha phải tồn tại từ frame đầu vào đến output.
- Đưa kiểm tra chiều rộng/cao chẵn về profile có yêu cầu tương ứng. Với profile không hỗ trợ alpha, từ chối rõ hoặc yêu cầu nền ghép explicit; không âm thầm bỏ alpha.
- Mở rộng verify() theo profile, kiểm số frame, timing, streams và decode; giữ atomic output và cleanup khi lỗi/hủy.
- Probe encode thật với profile mục tiêu; tên codec có trong danh sách chưa đủ.

**Nghiệm thu:**

- PNG giữ alpha 0, 128, 255; ghép trên nền sáng/tối đúng, không halo.
- Video alpha phải decode lại bằng decoder được chỉ định là giữ alpha và đối chiếu dữ liệu alpha; metadata có alpha không đủ.
- Kiểm group opacity, clip, transition và sprite có biên bán trong suốt.
- MP4 mặc định và audio cũ vẫn đúng.
- FFmpeg lỗi/hủy render không làm hỏng file đích đã tồn tại.
- Profile chưa được chạy thật phải ghi chưa xác minh; không quảng bá như tính năng hoàn chỉnh.

## 11. M8 — Benchmark, tài liệu và release candidate

Benchmark hiện đi kèm chỉ có 12 frame 320×180, không tính encode; cần mở rộng bằng chứng thay vì suy ra hiệu năng 1080p từ kết quả đó. [S5]

**Ma trận đo đề xuất:**

| Nhóm cảnh | Quy mô | Mục đích |
| --- | --- | --- |
| Scene graph | 10/100/1.000 node nhỏ; group nông/sâu | Chi phí duyệt, culling và cấp phát |
| Nhân vật | Nhiều actor và handoff/release | Transform, ràng buộc và render |
| Đồ họa | Text tiếng Việt, particles, blur, shadow | Tác vụ CPU/GPU hỗn hợp |
| Video hoàn chỉnh | Nhiều scene, transition và audio | Tốc độ export thực tế |
| Chạy dài | Một bài 60 giây, streaming | RSS/cache/cleanup theo thời gian |

- Chạy 720p và 1080p trên workload phù hợp; benchmark nặng dùng job riêng, không ép mọi unit-test chạy toàn ma trận.
- Tách render-only, startup/probe và toàn bộ export. Có warm-up và ít nhất ba lượt đo được báo riêng; công bố median, cấu hình, môi trường, seed, peak RSS và file output.
- So baseline cùng máy, cùng workload và chất lượng output. CPU một/nhiều worker là các trường hợp riêng; GPU upload/native và hardware encoder chỉ ghi khi chạy thật.
- Đo render-only với encoder tách biệt; khi so export phải cố định encoder/profile hoặc ghi rõ khác biệt để tránh gán nhầm lợi ích cho renderer.
- Kiểm wheel đã cài trong thư mục sạch, sdist, fonts và ví dụ theo đúng bản phát hành.
- Có một demo tích hợp camera, interaction, subtitle có timestamp, preview và export để kiểm tương tác giữa các tính năng; tính năng chưa triển khai được ghi rõ trong phạm vi demo.
- CI kiểm các OS/Python được dự án cam kết hỗ trợ. Phần GPU/provider không chạy trong CI thông thường cần báo cáo phần cứng riêng.
- Sửa tài liệu không nhất quán, đặc biệt ví dụ AudioCue(loop=True) và câu “Không loop”. [S3]
- Giữ một bộ verification hiện tại; lịch sử nằm trong Git, tránh nhiều file “final” mâu thuẫn.
- Báo rõ PASS/FAIL/SKIP/INCOMPLETE. Kiểm layout chỉ lấy mẫu hoặc test dùng mock phải nêu đúng phạm vi.

**Nghiệm thu cuối:** regression và API cũ qua; demo mới chạy; số đo trước/sau có thể tái lập; hạn chế legacy/GPU/provider/codec còn lại được ghi rõ. Bàn giao release candidate và hướng dẫn phát hành, không tự publish theo kế hoạch này.

## 12. Quy tắc bàn giao từng milestone

Mỗi milestone phải có:

- **Trạng thái:** TODO / IN PROGRESS / DONE / BLOCKED.
- **Thay đổi:** hành vi nào được sửa hoặc thêm, file/module chính và tác động API.
- **Bằng chứng:** lệnh đã chạy, môi trường, test/demo, số đo khi có.
- **Giới hạn:** phần chưa được kiểm chứng, lỗi còn lại và lý do.
- **Bước tiếp theo:** milestone đã đủ điều kiện bắt đầu.

Không đánh dấu DONE chỉ vì đã viết code, thêm một option CLI hoặc mock thành công.

## 13. Nguồn tham chiếu

Các mô tả hiện trạng trong kế hoạch dựa trên bản 1.0.2 đã kiểm tra. Những API, tiêu chí và milestone phía trên là thiết kế đề xuất.

- **S0 — Bản phát hành:** https://pypi.org/project/motionkit2d/1.0.2/
- **S1 — Scene graph:** https://github.com/dangminhtai/motionkit2d/blob/8564687fc5ed9443bc1914b8127d230923e743df/src/motionkit2d/scene_graph.py
- **S2 — GPU:** https://github.com/dangminhtai/motionkit2d/blob/8564687fc5ed9443bc1914b8127d230923e743df/docs/gpu.md
- **S3 — API và giới hạn tương tác/âm thanh:** https://github.com/dangminhtai/motionkit2d/blob/8564687fc5ed9443bc1914b8127d230923e743df/docs/guide.md
- **S4 — Export:** https://github.com/dangminhtai/motionkit2d/blob/8564687fc5ed9443bc1914b8127d230923e743df/src/motionkit2d/export.py
- **S5 — Benchmark:** https://github.com/dangminhtai/motionkit2d/blob/8564687fc5ed9443bc1914b8127d230923e743df/verification/benchmark.json
- **S6 — Phạm vi kiểm chứng:** https://github.com/dangminhtai/motionkit2d/blob/8564687fc5ed9443bc1914b8127d230923e743df/docs/verification.md
- **S7 — Báo cáo kiểm chứng 1.0.2:** https://github.com/dangminhtai/motionkit2d/blob/8564687fc5ed9443bc1914b8127d230923e743df/verification/report.json

