# MotionKit2D v0.3 — GPU

## Phạm vi đã thống nhất

Nâng thư viện để tận dụng GPU, giữ API v0.2. Không sửa project/video của người dùng ngoài ví dụ riêng cho v0.3.

## Kế hoạch

- [x] Đọc pipeline, CLI, API và test hiện hữu; phát hiện RTX 3050 4 GB và FFmpeg NVENC.
- [x] Backend ModernGL tùy chọn: GPUCanvas, hình học batch, sprite/text cache, downsample và transition trên GPU.
- [x] Scene.gpu_paint tùy chọn và fallback về painter Pillow cũ.
- [x] Encoder auto/cpu/nvenc/qsv/amf với probe encode thật theo kích thước/fps/preset.
- [x] Render frame CPU song song, hàng đợi giới hạn theo worker, hỗ trợ Windows spawn từ project path.
- [x] CLI, GPU.md, API/README/PROMPT, ví dụ và version 0.3.0; wheel đã build/cài trong .venv-accept.
- [x] 23 test PASS từ wheel đã cài, render và full decode bốn benchmark cùng hai CLI demo; số đo/giới hạn ở acceptance_v03.md.

## Kết quả

- Benchmark 60 frame 1080×1920: CPU+x264 16.22 s; native GPU+NVENC 3.01 s (5.39×);
  CPU hai worker+NVENC 9.08 s. Không tuyên bố đây là hệ số cho mọi video.
- Ép legacy Pillow qua GPU resize chậm hơn (17.45 s), nên auto đo resize thực tế;
  nhiều worker giữ resize trên CPU để giảm truyền dữ liệu.
- GPU GL thực tế là Intel Iris Xe; NVENC trên NVIDIA RTX 3050. Không tự sửa cấu hình GPU Windows.
- Đã xem ảnh decode đối chiếu CPU/GPU, không phát video GUI; không nghiệm thu lại video người dùng.

## Giới hạn phải công bố

- GPU không tự tăng tốc mọi lệnh Pillow tùy ý trong project cũ.
- NVENC và CRF x264 không tương đương chất lượng tuyệt đối.
- Không tuyên bố nhanh hơn nếu chưa đo; GPU có chi phí truyền ảnh và đọc kết quả.
- Không commit/push/deploy.
