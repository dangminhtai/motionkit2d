# Prompt tạo video với MotionKit 2D v1.0

Đọc V1.md cho API contract, preflight/QC và giới hạn phiên bản hiện tại.

Dán brief vào cuối prompt này. Đọc README.md, API.md và ví dụ trước khi sửa.

```text
Dùng MotionKit 2D v1.0 để dựng video 2D bằng Python/JSON và render MP4 thật.
Đọc README.md, API.md, examples/classroom.py, examples/vao_lop.py và
examples/loi_hoi_tham.py. Tra python -m motionkit2d --catalog để tìm asset,
kích thước, anchors, tham số và cách gọi; ưu tiên dùng lại thành phần sẵn có.
Đọc GPU.md và examples/gpu_showcase.py nếu cần tốc độ. Với painter chỉ dùng
primitive được hỗ trợ, khai báo Scene(..., gpu_paint=paint); code Pillow tùy ý
cần giữ paint CPU hoặc viết gpu_paint riêng. Không tự coi Image.filter/numpy
là chạy GPU. Dùng --devices và report thực tế để biết thiết bị/encoder.
Ưu tiên --speed fast --backend auto --encoder auto; project cũ dùng --workers
auto. Đừng ép GPU resize nếu chi phí upload/readback đo được chậm hơn CPU.

Viết project riêng có VIDEO = Video(...). Tách appearance, pose và motion:
- Character + Appearance cho nhân vật, stand/walk/reach/sit và pose_transition.
- Prop + catalog cho đạo cụ; Asset('package.name',...) để thêm đồ riêng.
- Dùng entity.anchor(name,t) cho tương tác, không đoán vị trí bàn tay từ ảnh.
- Attachment để cầm/thả; release phải trùng cue kết thúc đưa tay và bắt đầu rút tay.
- Khai báo Cues một lần. Nếu scene không bắt đầu ở giây 0, cộng scene start
  vào cue local khi tạo AudioCue trên timeline toàn video.
- Dùng Layout.safe và text_block, giữ nguyên dấu tiếng Việt và newline chủ động.
- Khi đổi tỷ lệ canvas, đổi layout và appearance, dùng lại logic hành động/cue.
- Chọn Transition(mode='overlap') nếu muốn cả hai cảnh chuyển động trong blend;
  mặc định freeze giữ tương thích cũ. Tính tổng frame theo API.md.

Không cần dịch vụ trả phí. AudioCue nhận file có sẵn với start/volume riêng;
không có file thì xuất im lặng hoặc tự tạo âm thử và ghi rõ đó là âm thử.
Render bằng package đã build/cài, không chỉ import src. Xuất storyboard và strip
liên tiếp quanh tương tác. Mở ảnh kiểm tra tay/quai, chân/ghế, dấu và clipping.
So tọa độ anchor, tính liên tục khi thả và tính nhất quán khi lấy frame ngẫu nhiên.
Chạy --verify để kiểm metadata và giải mã toàn bộ. Có audio thì kiểm waveform
trước/sau cue, không chỉ đếm stream. Sửa và render lại khi thấy lỗi.

Brief:
- Chủ đề/kịch bản: [...]
- Thời lượng/nhịp/cue bắt buộc: [...]
- Kích thước và FPS: [...]
- Ngoại hình/mỹ thuật: [...]
- Nhân vật và đạo cụ/tương tác: [...]
- Câu chữ phải giữ nguyên: [...]
- Audio có sẵn hoặc im lặng: [...]
- Bàn giao: MP4, source project, storyboard, strip và lệnh tái lập.

Báo rõ PASS/FAIL/BLOCKED/NOT TESTED; phân biệt test tự động và ảnh đã mở.
Không nói đã xem chuyển động bằng video nếu chỉ mở storyboard/frame.
```
# Bổ sung cho v0.4

Đọc `UPGRADE.md` và tra source trước khi dùng API mới. Có thể dùng
`examples/episode.json` cho manifest runtime, hoặc `examples/director.py` cho
choreography Python với attachment. Dữ liệu NEON `schema_version: "1.0"`
cần adapter sang engine `schema_version: 1`; không mặc định tương thích.
Action social/object là gesture; phải thiết kế contact/release và kiểm anchor.
QC/BPM là heuristic, không tự xác nhận chất lượng video hoặc toàn bộ roadmap.
