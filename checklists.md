# Tiến độ và bằng chứng v0.2

- [x] Baseline v0.1: 5/5 PASS với PYTHONPATH=src sau lỗi chưa cài package
- [x] Rig, appearance, pose, actions; transform/anchor và attachment
- [x] School registry và custom asset
- [x] Cue, overlap, layout/text, audio
- [x] Ví dụ Vào lớp ngang/dọc dùng chung logic
- [x] Test cũ/mới từ source: 16/16 PASS
- [x] Build wheel và test qua package đã cài: 16/16 PASS (output/tests_installed.txt)
- [x] Render/verify demo cũ và hai MP4 nghiệm thu: cả ba metadata/full decode PASS
- [x] Storyboard và strip, soát ảnh thật: hai strip 79–90, các storyboard, frame 84/174 và PNG decode MP4
- [x] Tài liệu và lệnh chạy lại: README.md, API.md, PROMPT.md, acceptance.md

Chỉ đánh dấu sau khi có bằng chứng. Báo cáo QA cuối nằm trong acceptance.md.

## Sửa lỗi quyền file Windows
- [x] Tái hiện File not found trong MPC ngoài sandbox; xác định Permission denied.
- [x] Sửa staging renderer để kế thừa quyền thư mục đích.
- [x] Thêm test DACL; suite source 17/17 PASS.
- [x] Sửa ACL ba MP4 hiện có; MPC ngang đã hiện Playing, H264/AAC.
- [x] Build/cài wheel mới; suite 17/17 PASS; render/verify lại ba MP4; cả hai bản mới đã Playing trong MPC ngoài sandbox.
