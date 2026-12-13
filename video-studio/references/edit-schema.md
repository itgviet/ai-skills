# Edit Schema & Web Studio API

## `src/edit/<video>.yaml`

```yaml
scenes:
  A01:
    - {clip: clips/qs-roomplan/A01.mp4, kind: web, qr: register}
  A03:
    - {frame: 1, secs: 2.4}
    - clip: clips/qs-roomplan/A03.mp4
      kind: phone
      taps: [2.83, 6.19, 8.61]
      blur:
        - [0, 0.605, 1, 0.065, 0, 9.0]
  S05:
    - {image: assets/gen/s05-operator.png, kind: photo, focus: [0.6, 0.42], share: 0.55}
    - {image: clips/qs-roomplan/S05-scanning.png, kind: phone, share: 0.45}
```

- `clip`: đường dẫn clip `.mp4` (tương đối từ gốc dự án). `kind`: `web` (1920×1080) hoặc `phone` (dọc).
- `frame`: số thứ tự frame storyboard đã duyệt (`build/frames-anim/<vid>__<sid>.<frame>.png`).
- `image`: ảnh tĩnh; `kind: phone` hoặc `photo` (zoom chậm về `focus: [fx, fy]`).
- `taps`: danh sách giây trong clip cần giữ tốc độ 1×; khoảng giữa tự tăng tốc để khớp thời lượng lời thoại.
- `blur`: danh sách `[x, y, w, h, from_sec, to_sec]` (tọa độ chuẩn hóa `0..1`, thời gian theo giây clip).
- `secs` / `share`: chia thời lượng cảnh giữa nhiều segment.
- `telop: false`: tắt thanh telop cho segment đó.

## Version Snapshot (`versions/<video>/vN/`)

Mỗi lần commit version trên Web Studio tạo thư mục `versions/<video>/vN/`:
- `edit.yaml`: bản sao `src/edit/<video>.yaml`
- `script.yaml`: bản sao `src/<video>.yaml`
- `meta.json`: `{ "version": "v1", "created_at": "...", "note": "..." }`
- `<video>.mp4`, `<video>.srt` (nếu đã render ở `gates/G5-final/`)
