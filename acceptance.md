# MotionKit 2D v0.2 — nghiệm thu 2026-11-29

Source đã nâng lên 0.2.0; wheel: `dist/motionkit2d-0.2.0-py3-none-any.whl`.
**Cập nhật sau phản hồi playback:** đã xác định và sửa lỗi DACL Windows khiến
desktop user không đọc được MP4 do sandbox xuất. Xem mục sửa lỗi cuối báo cáo;
nhận định nghiệm thu ban đầu chưa kiểm tra quyền ngoài sandbox là thiếu sót.
Không làm từ ZIP nên không cần bản ZIP đóng gói lại. Không commit/push/deploy.

## Mở trước

1. `output/vao_lop_storyboard.png` và `output/vao_lop_doc_storyboard.png`: 10 mốc hành động.
2. `output/vao_lop.mp4` và `output/vao_lop_doc.mp4`: hai video nghiệm thu thật.
3. `output/vao_lop_release_strip.png`, `output/vao_lop_doc_release_strip.png`:
   12 frame liên tiếp 79–90, thả tại frame 84 / 3.5 giây.
4. `README.md`: lệnh tái lập PowerShell; `API.md`: API và ba recipe.

## Môi trường và cách kiểm chứng

Python 3.12.4, FFmpeg/ffprobe trong PATH. Build bằng `python -m build --wheel --no-isolation`,
cài wheel vào `.venv-accept` (dùng chung dependencies hệ thống qua system-site-packages).
Acceptance xác nhận import từ `.venv-accept/Lib/site-packages/motionkit2d`, không từ src.
Render qua public CLI `python -m motionkit2d`; console entry point `motionkit2d.exe --catalog`
cũng đã chạy thành công. `tools/acceptance.py` tái lập suite, ba render và kiểm chứng.

Baseline: lần đầu chạy unittest lỗi ModuleNotFoundError vì package chưa cài.
Sau khi chỉ định PYTHONPATH=src, **5/5 test v0.1 PASS trước khi sửa**.
Sau nâng cấp: **16/16 PASS** từ source và wheel đã cài. Sau bổ sung assertion
raster text và audio onset, suite wheel tiếp tục **16/16 PASS**.
Sau sửa lỗi quyền file, thêm regression test DACL: **17/17 PASS** từ source và
wheel được build/cài lại.
Log suite: `output/tests_installed.txt`. Metadata/tín hiệu:
`output/acceptance_results.json`.

## QA tự động

Mỗi dòng có kết quả thực tế; severity/priority chỉ mức ảnh hưởng nếu hồi quy.

| Trạng thái | Hạng mục / tái hiện | Expected | Actual | Severity / ưu tiên |
| --- | --- | --- | --- | --- |
| PASS | 5 test v0.1 trong suite | Giữ API cũ và freeze transition | Không cần sửa demo cũ; suite cũ PASS | High / P1 |
| PASS | `test_anchors_follow_pose_scale_rotation_flip` | Quai trùng tay <=1e-8 px | 3 scale × 3 góc × 2 hướng; child cũng xoay/lật; nhiều thời điểm PASS | High / P1 |
| PASS | `test_release_on_seat_and_hand_withdraws` | Không nhảy tại release, đáy chạm seat, tay rút | Giới hạn trái cue liên tục; transform đóng băng; tay cách >10 px; hip/seat và foot/floor khớp ở hai tỷ lệ | High / P1 |
| PASS | `test_random_frame_pixels_equal_sequential` | Cùng pixel khi đổi thứ tự | Frame quanh release của cả hai tỷ lệ byte-identical khi shuffle | High / P1 |
| PASS | `test_cue_change_updates_entire_interaction` | Đổi release cập nhật pose, attachment, audio | Cue đổi 3.5→4s; các consumer cùng thời điểm, đáy vẫn trên seat | High / P1 |
| PASS | `test_pose_boundaries_and_hold` | Giữ pose và nối liên tục | Đúng endpoint, giữ sau end, sai số giới hạn trái <=1e-8 | Medium / P2 |
| PASS | `test_moving_overlap_boundary_clocks` | Hai scene tiếp tục chuyển động | 10+10−4=16 frame; outgoing local 6→9, incoming 0→3; endpoints đúng cho crossfade/dip/slide | High / P1 |
| PASS | `test_no_triple_overlap` | Không âm thầm bỏ motion cảnh thứ ba | ValueError với overlap quá dài | Medium / P2 |
| PASS | `test_vietnamese_wrapping_and_bounds` | Safe rect, text dài/dấu/newline không tràn | Glyph widths, actual raster bounds, mọi joint và góc props đều trong safe rect ở các mốc; overflow báo lỗi | Medium / P2 |
| PASS | `test_registry_custom_prop` | Thêm asset không sửa lõi | Custom book vẽ được, anchor xoay đúng; duplicate bị từ chối | Medium / P2 |
| PASS | `test_delayed_mixed_audio_waveform` | Delay/gain đúng, giữ audio cũ | Hai tone ở .4/.8s, onset sai số <=10ms, gain tỉ lệ 2±.15; silence trước/giữa; legacy single track PASS | High / P1 |
| PASS | CLI `--strip 79:91`, `--frame`, `--catalog` | Public entry points dùng được từ wheel | PNG và JSON đã tạo thực tế | Medium / P2 |
| PASS | `test_export_inherits_destination_permissions` | ACL MP4 bằng file thường tạo trong thư mục đích | DACL giống nhau, decode PASS; thêm sau lỗi playback thực tế | High / P1 |

## MP4 thực tế

Cả ba đã ffprobe đếm frame và FFmpeg giải mã **toàn bộ video/audio** với
`-xerror`; H.264, yuv420p, decode=ok.

| Video | Kích thước | FPS | Frame | Giây | Audio |
| --- | --- | --- | --- | --- | --- |
| loi_hoi_tham.mp4 | 960×540 | 30 | 264 | 8.8 | Im lặng |
| vao_lop.mp4 | 960×540 | 24 | 197 | 8.208333 | 1 AAC stream |
| vao_lop_doc.mp4 | 540×960 | 24 | 197 | 8.208333 | 1 AAC stream |

Thời lượng brief 8.2s được round sang 197 frame theo quy ước của Video.
Hai bản mới dùng cùng hành động/cue, bản dọc đổi áo, tóc dài và tỉ lệ đầu.
Âm thử nguyên bản tạo bằng `examples/make_demo_audio.py`, dài .18s, bắt đầu 3.5s,
gain .55. Waveform giải mã từ từng MP4: RMS trước cue (3.2–3.45s) = 0,
trong cue (3.54–3.64s) ≈0.104811, sau cue (3.75–3.9s) = 0.

## Kiểm tra bằng mắt — ảnh đã mở

**PASS trong các mẫu đã mở**, không suy rộng thành đã xem playback toàn video:

- Storyboard demo v0.1 và storyboard 10 mốc của cả hai bản mới.
- Cả hai dải 12 frame 79–90: tay/quai trùng nhau trước thả, không thấy balô nhảy,
  tay rút sau cue; balô giữ chỗ trên ghế.
- Frame ngang 84, ngang/dọc 174: balô trên ghế đầu, hông chạm ghế thứ hai,
  chân ở sàn; nội dung chính không clipping, chữ tiếng Việt đọc được.
- PNG giải mã trực tiếp từ cả hai MP4 ở 3.5s:
  `output/vao_lop_decoded_release.png`, `output/vao_lop_doc_decoded_release.png`.
- Đã sửa lỗi caption đè bảng ở bản ngang trước khi render nghiệm thu;
  đã chỉnh pose ngồi để giữ bàn chân trên sàn. Ảnh cuối không thấy hai lỗi này.

## Giới hạn / chưa kiểm tra

- **NOT TESTED:** đánh giá bằng mắt toàn bộ playback GUI và nghe audio trực tiếp.
  Sau sửa DACL đã mở bằng MPC-HC ngoài sandbox và đọc trạng thái Playing;
  chuyển động được soát qua storyboard/strip và test tọa độ/pixel, audio bằng waveform.
- Rig có mỹ thuật procedural đơn giản; không có collision/physics, solver nhiều
  khớp toàn thân hay tự tạo video từ ngôn ngữ tự nhiên. Agent viết Python dựa trên brief.
- Reach hiện có hai đoạn tay cố định; tỉ lệ hình thể cực đoan có thể làm đích vượt tầm,
  cần điều chỉnh target/layout. School props vẽ procedural, chưa có góc nhìn 3D.
- Text wrap/shrink cho tiếng Việt; không có hyphenation phức tạp hay rich-text block.
  Asset/character traversal là do project quyết định, không tự resolve vòng attachment.
- Audio nhiều cue đã test bằng tone tự tạo, chưa nghiệm thu nhạc/voice người thật.
  Mix không normalize: cần chọn gain tránh clipping. Môi trường khác/Python khác chưa test.

## Chạy lại

```powershell
python -m build --wheel --no-isolation
python -m venv --system-site-packages .venv-accept
.\.venv-accept\Scripts\python.exe -m pip install --no-deps --force-reinstall .\dist\motionkit2d-0.2.0-py3-none-any.whl
.\.venv-accept\Scripts\python.exe tools\acceptance.py
```

Các recipe tạo nhân vật, custom prop có anchor và cue/audio nằm trong `API.md`.
`PROMPT.md` là prompt dùng lại cho brief mới. Source v0.2 ở `src/motionkit2d`.

## Lỗi playback Windows đã sửa

- **FAIL ban đầu, High/P1:** người dùng mở MP4 trong MPC-HC thấy File not found.
  Tái hiện ngoài sandbox: file có size đúng nhưng Get-FileHash/ffprobe báo
  Access denied/Permission denied. File association và command line đều trỏ đúng.
- **Nguyên nhân:** `TemporaryDirectory` trên Windows tạo DACL riêng chỉ cho owner,
  SYSTEM và Administrators. Renderer encode bên trong rồi `replace` ra output;
  file di chuyển giữ DACL đó. Owner là tài khoản sandbox nên desktop user không đọc được.
  Kiểm tra FFmpeg chỉ dưới sandbox không bắt được lỗi này.
- **Sửa code:** staging file có tên UUID, được tạo exclusive trực tiếp trong
  thư mục đích để kế thừa DACL bình thường; vẫn atomic replace sau encode và
  cleanup khi lỗi. Không mở quyền Everyone hay thay ACL toàn bộ repo.
- **Khắc phục artifacts cũ:** reset DACL đúng ba MP4 và wheel về quyền kế thừa
  từ thư mục cha. Cả wheel và renderer đã được build/cài lại.
- **Bằng chứng ngoài sandbox sau sửa quyền:** MPC-HC mở `vao_lop.mp4`, title đúng
  tên file, timeline `00:01 / 00:08`, trạng thái
  `Playing [H/W] [H264 960x540] [AAC mono]`; Get-FileHash và ffprobe đọc thành công.
- Công cụ tái hiện: `tools/diagnose_playback.ps1 -VideoPath output\vao_lop.mp4`.
  Script mở một cửa sổ MPC mới, đọc metadata, command line và UI status; cần chạy
  dưới tài khoản desktop để kiểm khả năng đọc chéo với tài khoản sandbox.
- **Nghiệm thu cuối sau render lại từ wheel đã sửa:** suite **17/17 PASS**,
  cả ba MP4 metadata/full decode PASS. Hai file mới mở ngoài sandbox bằng MPC-HC:
  `vao_lop.mp4` → `00:02 / 00:08`, Playing H264 960x540 / AAC mono;
  `vao_lop_doc.mp4` → `00:02 / 00:08`, Playing H264 540x960 / AAC mono.
  Không phải chỉ sửa quyền cho file cũ: kết quả xuất mới đã được kiểm tra.
