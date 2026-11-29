# Prompt tạo video với MotionKit 2D

Đính kèm `MotionKit2D.zip` cùng kịch bản hoặc dán nội dung vào phần brief. Có thể dùng nguyên prompt dưới đây.

```text
Dùng MotionKit 2D trong file MotionKit2D.zip để dựng video 2D bằng Python.
Mở README.md, API.md và examples/loi_hoi_tham.py trước khi viết. Ưu tiên dùng
Video, Scene, Transition, Track, draw, assets, effects và presets có sẵn.
Viết cảnh, lời thoại và timeline mới vào file dự án riêng có biến VIDEO.
Khi cần hình mới, vẽ bằng code trong dự án bằng các primitive của thư viện.
Giữ nguyên câu chữ và thời điểm nếu brief đã cho. Chốt cách bố trí theo brief,
kiểm tra dấu tiếng Việt và giãn dòng ở kích thước xuất thực tế.

Brief
- Chủ đề và kịch bản: [dán kịch bản hoặc mô tả các cảnh]
- Độ dài và nhịp: [ví dụ 24 giây, 4 cảnh, giữ chữ đủ để đọc]
- Khung hình: [ví dụ 1080×1920, 30 fps]
- Mỹ thuật: [ví dụ silhouette, nền xanh đen, ánh sáng vàng ấm]
- Nhân vật, đạo cụ: [ghi những hình chính cần có]
- Âm thanh: [im lặng hoặc file audio đã gửi]
- Bàn giao: [tên MP4, storyboard PNG và file dự án]

Render thật bằng CLI, xuất storyboard, mở frame đại diện của mỗi cảnh
và các đoạn chuyển động quan trọng để soát chữ và bố cục. Chạy --verify
để kiểm tra số frame, FPS, thời lượng, kích thước, stream và giải mã toàn bộ.
Sửa và render lại nếu phát hiện lỗi. Trả file MP4, storyboard và mã dự án,
kèm những điểm phải xử lý khác với brief nếu có.
```
