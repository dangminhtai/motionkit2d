# MotionKit 2D v0.2

## Phạm vi và kiến trúc
- Giữ API v0.1; bổ sung rig/appearance/pose/actions và asset registry Python.
- Transform đồng nhất cho hình và anchor; attachment được lấy mẫu theo thời gian,
  đóng băng transform tại cue thả, không phụ thuộc thứ tự render.
- Cue có tên dùng chung cho chuyển động, attachment và audio.
- Transition `mode="overlap"` trừ số frame chồng khỏi tổng; mặc định giữ v0.1.
- Layout safe rect và text wrap đo glyph; audio nhiều cue qua FFmpeg.

## Thứ tự
1. Baseline, rig và props school, registry, attachment.
2. Cue, transition, layout, audio; ví dụ ngang/dọc chung choreography.
3. Test tọa độ, random access, frame biên, layout, audio waveform.
4. Build wheel, cài môi trường riêng; CLI render demo cũ và hai video mới.
5. Storyboard, frame strip, mở ảnh, ffprobe/full decode; cập nhật tài liệu.

## Nghiệm thu
- Baseline và suite mới PASS; sai số anchor <= 1e-8 design pixel.
- Không nhảy tại frame thả; balô ở ghế, nhân vật sang ghế kế và ngồi.
- Hai MP4 thật, storyboard và dải frame; kiểm tra bằng mắt, metadata và decode.
- README/API/PROMPT và lệnh tái lập phản ánh đúng API đã chạy.

## Hoàn tất
- Baseline 5/5 PASS; sau nâng cấp 16/16 PASS từ source và wheel đã cài.
- Ba MP4 đã render/ffprobe/full decode; hai bản mới có kiểm waveform cue 3.5s.
- Storyboard, strip 79–90 và ảnh decode đã mở kiểm tra; chi tiết acceptance.md.
- Không còn hạng mục triển khai bắt buộc; giới hạn playback GUI ghi rõ trong báo cáo.

## Sửa lỗi playback Windows sau bàn giao
- Tái hiện MPC-HC báo File not found; ngoài sandbox ffprobe thực tế Permission denied.
- Nguyên nhân: MP4 di chuyển từ TemporaryDirectory giữ DACL riêng của tài khoản sandbox.
- Renderer chuyển staging sang file trong thư mục đích, giữ publish atomic và kế thừa ACL.
- Reset ACL đúng ba MP4 đã xuất; bổ sung regression test và nghiệm thu lại ngoài sandbox.
