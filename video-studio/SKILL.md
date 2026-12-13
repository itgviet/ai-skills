---
name: video-studio
description: "Dùng khi cần xây dựng video hướng dẫn, video demo sản phẩm hoặc tài liệu video theo quy trình chuẩn (brief, kịch bản, storyboard, animatic, quay/chụp, dựng bản cuối) kèm hệ thống Web Editor có timeline trực quan, kéo-thả vùng làm mờ, re-render theo cảnh và quản lý version (v1, v2, diff, rollback). Dùng cả khi người dùng chỉ nói \"làm video hướng dẫn cho app X\", \"dựng video demo\", \"mở web edit video\". Không dùng cho trang hướng dẫn HTML tĩnh không có video → user-guide-builder; sơ đồ kiến trúc/luồng đơn lẻ → archify; ảnh/asset tĩnh → visual-artist; đóng gói quy trình thành skill → skill-factory."
compatibility: "Cần Python 3.10+, PyYAML, Pillow và ffmpeg/ffprobe trong PATH. TTS cần boto3 (AWS Polly) nếu tạo voice mới."
metadata:
  version: "1.0.0"
  author: "itgviet"
  last_updated: "2026-12-03"
---

# [SKILL-DEV-007] Video Studio — Quy trình làm video & Web Editor quản lý version

Xây dựng video hướng dẫn/demo đa cảnh theo quy trình cổng kiểm duyệt **G0 → G5** (rút từ dự án InsightScanX `tutorial-videos`) và cung cấp **Web Studio Editor** (`scripts/studio_server.py`) để chỉnh sửa trực tiếp từng cảnh, xem trước hộp làm mờ (PII blur), re-render từng cảnh và quản lý version (`v1`, `v2`, diff, rollback) trên trình duyệt.

## Gotchas

- **Đừng quay thật trước khi chốt nhịp (G3 Animatic).** Ghép ảnh storyboard + TTS + phụ đề thành animatic trước để đo thời lượng từng cảnh; quay thật theo thời lượng đó tránh phải quay lại hoặc cắt mất thao tác quan trọng.
- **Tài khoản demo & thông tin nhạy cảm (PII):** Không ghi tên org thật, email thật, thanh AutoFill bàn phím, danh sách dự án khác hoặc badge `DEV`/hạn mức AI vào bản cuối. Dùng `blur: [[x, y, w, h, from, to]]` (tỉ lệ `0..1` theo khung hình, giây theo clip) hoặc crop mép dưới điện thoại.
- **Phụ đề không được đè nút bấm.** Khung điện thoại trên canvas 1920×1080 đặt cao hơn vùng phụ đề 2 dòng (kết thúc khoảng `y = 880` trên 1080p) để nút `スキャン開始` / `完了` luôn nhìn rõ.
- **Chụp/quay trên môi trường dev/staging trước** và tuân thủ quy tắc dữ liệu demo (phòng/khu vực nhỏ gọn đúng nghiệp vụ, không dùng dữ liệu khách hàng thật).
- **Re-render từng cảnh để tiết kiệm thời gian & chi phí TTS:** Giữ audio Polly đã cache, chỉ render lại cảnh vừa sửa (`--scenes S05,S06`), không chạy lại TTS khi chưa đổi lời thoại.
- **Python trên Windows:** Luôn chạy `python -X utf8` để tránh lỗi encoding UTF-8 với tiếng Việt và tiếng Nhật.
- **Mọi thay đổi trên Web Editor phải được commit version (`v1`, `v2`...)** trước khi gửi duyệt hoặc xuất bản để có thể diff và rollback tức thì.

## Quy trình tự động (G0 → G5 + Web Studio)

Progress:
- [ ] 1. Khởi tạo dự án video (nếu chưa có): chạy `python -X utf8 scripts/init_video_project.py <thư_mục_dự_án>` để tạo khung `src/`, `clips/`, `assets/`, `gates/G0..G5/`, `versions/`.
- [ ] 2. **G0 Brief & G1 Script:** Chốt mục tiêu, ngôn ngữ, dữ liệu demo trong `src/<video>.yaml` (tách cảnh dùng chung vào `src/common.yaml`). Sinh audio thuyết minh & `timings.json` tự động bằng `python -X utf8 scripts/tts_engine.py --root <thư_mục> --video <id>` (ưu tiên Polly có cache, tự fallback sang Windows SAPI).
- [ ] 3. **G2 Storyboard & G3 Animatic:** Dựng khung hình mỗi cảnh hoặc chạy `python -X utf8 scripts/default_render.py --video <id>` để xuất bản dựng nháp có sẵn tiếng + phụ đề `.srt`.
- [ ] 4. **G4 Capture:** Phân loại từng cảnh theo nguồn (`edit` | `cms-auto` Playwright | `app-mac` Maestro | `iphone-manual`). Gom clip vào `clips/<video>/<scene>.mp4` hoặc tải lên trực tiếp qua nút **+ Tải file** trên Web Editor.
- [ ] 5. **G5 Edit & Web Studio:** Mở Web Studio Editor để tinh chỉnh trực quan và quản lý version:
  ```powershell
  python -X utf8 scripts/studio_server.py --root <thư_mục_dự_án> --port 8787
  ```
  - Dùng **Timeline đa track** (Cảnh / Telop / Blur) có zoom và playhead để kiểm tra nhịp toàn video.
  - Chỉnh `telop`, `section`, `segments` (`clip`, `frame`, `image`, `taps`, `blur`, `share`, `secs`) hoặc bấm **+ Kéo vẽ Blur** (`B`) khoanh trực tiếp trên preview.
  - Bấm tab **Review toàn bộ** để chạy xem trước toàn bộ video (kèm section, telop, phụ đề, blur) ngay trên trình duyệt, đánh dấu **✓ Đạt / ✗ Cần sửa** cho từng cảnh.
  - Chỉ khi tất cả cảnh đều **✓ Đạt**, nút **Xuất Video** mới mở khóa để render bản cuối, tự động lưu version mới và tải `MP4` / `SRT`.
  - Dùng **Lịch sử** để xem diff YAML giữa các version hoặc **Rollback**.
- [ ] 6. Kiểm tra bản cuối (không đè phụ đề, không lộ PII, khớp tiếng-hình) rồi mới bàn giao `gates/G5-final/<video>.mp4` và `.srt`.

## Cấu trúc thư mục dự án video chuẩn

```text
<project>/
├── src/
│   ├── common.yaml            # Cảnh dùng chung (vd. A01, A02, A03)
│   ├── <video>.yaml           # Kịch bản + telop + text JA/VI/EN
│   └── edit/<video>.yaml      # Danh sách dựng G5 (segments, taps, blur, qr)
├── clips/<video>/             # Clip quay màn hình từng cảnh (<scene>.mp4)
├── assets/                    # QR, logo, ảnh minh họa
├── gates/
│   ├── G0-brief/ ... G4-capture/
│   └── G5-final/              # <video>.mp4 + <video>.srt
├── versions/<video>/          # Snapshot bất biến: v1/, v2/... (edit.yaml, meta.json, .mp4, .srt)
└── tools/final_cut.py         # Renderer theo cảnh (tùy chọn tùy biến theo dự án)
```

Tham khảo định dạng `src/edit/<video>.yaml` và API của Web Studio trong [references/edit-schema.md](references/edit-schema.md).
