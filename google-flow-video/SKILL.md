---
name: google-flow-video
description: "Dùng khi cần tạo video AI bằng Google Flow (labs.google/fx/tools/flow) từ prompt văn bản, ảnh Start/End Frame hoặc ảnh tham chiếu (Ingredients) cho bất kỳ dự án nào, độc lập với VideoStudio. Dùng cả khi người dùng nói \"tạo video bằng Flow\", \"render clip Google Flow\", \"dùng Flow tạo video\". Không dùng cho dựng video hướng dẫn có Web Editor → video-studio."
compatibility: "Cần Python 3.11+, Playwright và Chrome profile đã đăng nhập Google Flow (mặc định D:\\VideoStudio\\automation\\chrome_profile hoặc --profile-dir)."
metadata:
  version: "1.0.0"
  author: "itgviet"
  last_updated: "2026-12-04"
---

# [SKILL-SUP-005] Google Flow Video Generator

Tạo clip video `.mp4` (9:16 hoặc 16:9) bằng Google AI Flow từ prompt, ảnh Start/End Frame hoặc Ingredients cho bất kỳ dự án/session nào, hoàn toàn độc lập với pipeline tiếng Anh của VideoStudio.

## Gotchas

- **Không chạy trùng Chrome profile:** Google Flow dùng persistent Chrome profile (`D:\VideoStudio\automation\chrome_profile` mặc định). Nếu có tiến trình khác đang dùng profile này (như VideoStudio render/publish), phải chờ xong hoặc truyền `--profile-dir` riêng.
- **Tránh từ nhạy cảm khiến Flow âm thầm drop card (`new=0`):** Prompt quá dài (>150 từ) hoặc chứa từ chỉ tuổi/cơ thể (`10-year-old`, `4-year-old`, `pre-teen`, `childlike`, `chest height`, `leaning down`) dễ bị bộ lọc Flow chặn. Script tự lọc các cụm này và tự retry 1 lần bằng prompt rút gọn nếu lần đầu không trả card.
- **Xác minh Start Frame đã gắn trước khi bấm Generate:** Chế độ `Frames` chỉ thực sự nhận ảnh khi nút `Start` biến mất sau upload; script tự kiểm tra và retry gắn lại nếu chưa nhận.

## Quy trình

Progress:
- [ ] 1. Xem tham số script: `python scripts/flow_generate.py --help`
- [ ] 2. Kiểm tra trước cấu hình (không tốn credit): chạy thêm `--dry-run` với `--prompt`, `--aspect`, `--length`, `--model`, `--output`
- [ ] 3. Chạy thật (bỏ `--dry-run`): nếu Chrome chưa đăng nhập Google Flow, chờ người dùng đăng nhập trong cửa sổ Chrome mở ra (tối đa 180s) rồi script tự render và lưu `.mp4` ra `--output`.
- [ ] 4. Kiểm tra JSON trả về trên stdout (`ok: true`, đường dẫn file `.mp4` tồn tại và dung lượng > 10KB).

```bash
python scripts/flow_generate.py \
  --prompt "Cinematic 3D product reveal of a sleek coffee cup on a sunlit wooden table, slow camera push-in, warm morning light" \
  --aspect 9:16 \
  --res 720p \
  --length 5 \
  --model "Omni 1.2 Flash" \
  --output "./out/coffee_reveal.mp4"
```

## Đầu ra

```json
{
  "ok": true,
  "output": "D:\\path\\to\\out\\coffee_reveal.mp4",
  "bytes": 2450123,
  "project_url": "https://labs.google/fx/tools/flow/project/...",
  "model": "Omni 1.2 Flash",
  "aspect": "9:16",
  "length_sec": 5
}
```
