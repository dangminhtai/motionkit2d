# Roadmap implementation v0.5 → v1.0

v0.4 đã được người dùng commit: 1bc9075. Giữ API cũ; mỗi mốc có test và commit riêng.

| Mốc | Phạm vi nghiệm thu | Trạng thái |
|---|---|---|
| 0.5 | Constraints bố cục, collision query, đường đi tránh vật cản | IN PROGRESS |
| 0.6 | Polygon morph thực, emitter/trail/burst, gravity/collision/spring; hiệu ứng mở rộng | PENDING |
| 0.7 | Mixer audio độc lập, loudness FFmpeg, beat sync, TTS provider interface | PENDING |
| 0.8 | External preset/include resolver, schema runtime, validate/preflight CLI | PENDING |
| 0.9 | QC runner/report JSON, kiểm video decode, gate CLI, coverage rõ ràng | PENDING |
| 1.0 | API contract, docs migration, benchmark thực, wheel/source release và regression | PENDING |

Không tự chuyển mô tả sáng tác NEON thành phim, không sửa project hay publish.
Provider TTS dùng callback người dùng cấu hình, không cần khóa/mạng trong core.
Benchmark chỉ ghi môi trường đo thật; không suy rộng đa máy. QC không chứng nhận nghệ thuật.

- 0.5.0: regression PASS; `output/tests_0.5.0.txt`.

- 0.6.0: regression PASS; `output/tests_0.6.0.txt`.

- 0.7.0: regression PASS; `output/tests_0.7.0.txt`.

- 0.8.0: regression PASS; `output/tests_0.8.0.txt`.

- 0.9.0: regression PASS; `output/tests_0.9.0.txt`.
