# Nâng cấp abstraction MotionKit2D

Yêu cầu: bản đánh giá v0.3 người dùng đính kèm ngày 2026-11-30.
Giữ tương thích API v0.3; engine đa mục đích, không gắn NEON vào core.

## Các bước

- [x] Đọc source, CLI, renderer, tests và hướng dẫn; xác nhận tests/examples có thật.
- [x] Character Builder, Face, chuyển biểu cảm, action kết hợp theo nhóm khớp; mở rộng registry.
- [x] Scene graph phân cấp, camera, environment có anchor, composition/safe zone.
- [x] Easing, effect/transition registry, animated text.
- [x] Audio trim/loop/fade/envelope/ducking và phân tích tín hiệu/beat.
- [x] JSON compiler với validation và CLI; không chạy Python từ manifest.
- [x] QC hình ảnh/bố cục/audio; demo và tài liệu API/giới hạn.
- [x] Regression bản cuối: wheel cài riêng, 50/50 PASS gồm GPU; 31 file Python
  source trùng SHA-256 với bản cài. Hai demo render/full decode, ảnh đã mở.

## Bằng chứng / giới hạn

- Baseline: lệnh unittest đầu tiên không import được do package chưa cài trong Python hệ thống.
  Chạy lại với `PYTHONPATH=src`; kết quả cập nhật sau khi hoàn tất.
- Sau tìm kiếm cả thư mục Git ignore: tìm thấy 5 catalog/41 preset và schema ở
  projects/love_psychology. Đã đọc, không sửa project. Schema NEON là dữ liệu
  sáng tác/QA, khác schema runtime. Có PresetLibrary với explicit category adapter;
  chưa có adapter chạy toàn bộ 41 preset. Chi tiết UPGRADE.md.
- Các mốc v0.4–v1.0 trong đề xuất là roadmap, không phải bằng chứng ổn định/benchmark.
  Bản nâng cấp phát hành 0.4.0 với API cấp cao bổ sung; năng lực nâng cao chưa làm sẽ ghi rõ.

- Bằng chứng cuối: acceptance_v04.md và output/acceptance_v04.json.
- Lỗi phát hiện/sửa: endpoint Face bị sai số; caption công viên thiếu contrast;
  camera demo pan lộ mép raster background. Kiểm lại tương ứng trong báo cáo.
