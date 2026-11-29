# Kiểm chứng bản 1.0.0

## Bản vá tài liệu 1.0.1

[Log wheel 1.0.1](../verification/v1.0.1/tests-installed.txt): 62 test PASS trên
Windows/Python 3.12.4, gồm GPU Intel Iris Xe. [Manifest](../verification/v1.0.1/manifest.json)
ghi phạm vi: so hai wheel cho thấy chỉ hằng __version__ thay đổi, 35 module Python
còn lại giống byte. Ví dụ README được chạy qua CLI để xuất frame 12.
Kiểm YAML workflow ở local không được tính là đã chạy CI hoặc có provenance.

## Báo cáo lịch sử 1.0.0

Các file trong [verification/v1.0.0](../verification/v1.0.0/) được sao chép từ lần
nghiệm thu tại máy phát triển; không phải kết quả GitHub CI hay provenance.

| Bằng chứng | Phạm vi |
|---|---|
| [tests-source.txt](../verification/v1.0.0/tests-source.txt) | 62 unittest, source tree |
| [tests-installed.txt](../verification/v1.0.0/tests-installed.txt) | 62 unittest, wheel đã cài |
| [acceptance.json](../verification/v1.0.0/acceptance.json) | Demo preflight; H.264/yuv420p 320×180, 24 frame; full decode/QC |
| [benchmark.json](../verification/v1.0.0/benchmark.json) | 12 frame 320×180, ba lượt sau warm-up; không gồm encode |
| [manifest.json](../verification/v1.0.0/manifest.json) | Commit, hash wheel và hash các file bằng chứng |

Log cài wheel gồm kiểm GPU trên Intel Iris Xe. Đây là một cấu hình Windows/Python
3.12.4, không phải bằng chứng chạy trên mọi hệ điều hành hoặc GPU.

Đường dẫn máy cá nhân trong báo cáo JSON được thay bằng tên logic. Các metric,
findings và test status được giữ nguyên. Sanitization được ghi trong manifest.

Chưa kiểm bằng GUI player, chưa nghe giọng TTS từ provider thực, chưa render toàn
bộ preset project NEON. Hash file chứng minh tính toàn vẹn, không chứng minh danh tính người build.
