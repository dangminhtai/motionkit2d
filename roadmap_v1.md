# Roadmap implementation v0.5 → v1.0

v0.4 đã được người dùng commit: 1bc9075. Giữ API cũ; mỗi mốc có test và commit riêng.

| Mốc | Phạm vi nghiệm thu | Trạng thái |
|---|---|---|
| 0.5 | Constraints bố cục, collision query, đường đi tránh vật cản | PASS / 5b44061 |
| 0.6 | Polygon morph thực, emitter/trail/burst, gravity/collision/spring; hiệu ứng mở rộng | PASS / 6f684a5 |
| 0.7 | Mixer audio độc lập, loudness FFmpeg, beat sync, TTS provider interface | PASS / e53fd9a |
| 0.8 | External preset/include resolver, schema runtime, validate/preflight CLI | PASS / 0cac207 |
| 0.9 | QC runner/report JSON, kiểm video decode, gate CLI, coverage rõ ràng | PASS / 5fa05af |
| 1.0 | API contract, docs migration, benchmark thực, wheel/source release và regression | PASS; 62 installed tests, demo decode/QC PASS |

Không tự chuyển mô tả sáng tác NEON thành phim, không sửa project hay publish.
Provider TTS dùng callback người dùng cấu hình, không cần khóa/mạng trong core.
Benchmark chỉ ghi môi trường đo thật; không suy rộng đa máy. QC không chứng nhận nghệ thuật.

## Final evidence

- Wheel: 36 Python files identical to source; installed suite 62/62 PASS,
  output/tests_v1_installed.txt. Build stale modules được phát hiện và sửa bằng setup.cfg.
- output/acceptance_v1.json: JSON demo preflight 144 scene-local frames / 132
  output frames (overlap); roadmap demo 24 frames, H.264/yuv420p, full decode OK;
  QC PASS sau khi khai báo bounds bảo thủ cho custom painter/emitter.
- Đã mở roadmap storyboard. GUI playback và nghe real TTS: NOT TESTED.
- benchmarks/v1.json: CPU185.46 / GPU-upload251.57 fps, chỉ cảnh thử320×180.
- API/limits: V1.md. Không publish, không đổi project NEON.

- 0.5.0: regression PASS; `output/tests_0.5.0.txt`.

- 0.6.0: regression PASS; `output/tests_0.6.0.txt`.

- 0.7.0: regression PASS; `output/tests_0.7.0.txt`.

- 0.8.0: regression PASS; `output/tests_0.8.0.txt`.

- 0.9.0: regression PASS; `output/tests_0.9.0.txt`.

- 1.0.0: regression PASS; `output/tests_1.0.0.txt`.
