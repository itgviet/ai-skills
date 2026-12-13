# Mẫu brief cho phiên con (fleet-orchestrator)

Điền các trường trong `<…>` từ `fleet_plan` và `fleet_task`. **Dòng đầu tiên luôn là dấu kế hoạch**: hook chỉ đọc 2 KB đầu của tin
nhắn đầu tiên. Bỏ các dòng không áp dụng: dòng dữ liệu thật chỉ dành cho dự án `live_data`, dòng mô tả / AC chỉ khi có task.

```
[fleet-plan:<plan.id>]
Task #<task> (<project> · <type> · <sprint>): <title>
Repo: <repo> · nhánh gốc <base> · nhánh làm việc <branch>
Checkout: <"worktree riêng" | "thư mục chính, chuyển nhánh tại chỗ"> (lý do: <reason>)
Bước đầu tiên, trước khi sửa gì:
  - Nếu đang ở worktree app vừa tạo (nhánh claude/…): git branch -m <nhánh hiện tại> <branch>   (nếu <branch> đã có: git switch <branch>)
  - Nếu ở thư mục chính: git switch <branch>   (nếu chưa có: git switch -c <branch> <base>)
  - Đặt tiêu đề phiên: 🛠 Task #<task>: <tiêu đề ngắn>
Mô tả:
<description từ fleet_task, tối đa ~1500 ký tự>
Tiêu chí nghiệm thu:
- <acceptance…>
Luật:
- Làm theo rule-01 §4: khoá phạm vi, tìm nguyên nhân gốc trước, diff nhỏ nhất, tự review, chạy build/test thật.
- Không push, không deploy, không ghi OneTech / Feedback Hub, không đổi trạng thái task. Những việc đó do Điều phối làm sau khi người dùng duyệt.
- Commit trên <branch> khi build/test xanh (Conventional Commits).
- [DỮ LIỆU THẬT] Dự án có dữ liệu khách thật: chạy production-safety-guardrail trước mọi thao tác dữ liệu, migration hay deploy.
Xong mỗi lượt, báo về Điều phối 4 mục ngắn:
1. Đã sửa gì (file, vì sao)
2. Lệnh kiểm tra đã chạy + kết quả
3. Chưa kiểm được gì
4. Cần người dùng quyết gì (nếu có)
```

## Ví dụ một lượt (đã rút gọn)
Người dùng: "làm task 8979, còn 8882 thì nhắc phiên đang làm thêm phần export CSV"

1. `fleet_plan(task=8979)` trả `new_session` · ISX · isx-app · `fix/8979-roomplan-scan-writes-scan-type` · chuyển nhánh tại chỗ.
   Gọi `fleet_register` → `P-20261125-a1b2`. Gọi `fleet_task(8979)` lấy mô tả. Soạn brief như trên trong một khối code, kèm hướng dẫn:
   "Bấm New session → chọn thư mục `D:\Projects\NCISSX\isx-app`, không bật worktree → dán khối dưới làm tin nhắn đầu".
   Không gọi `start_session`: app chặn mở phiên ở repo ngoài workspace (R1).
2. `fleet_plan(task=8882)` trả `reuse_session`, phiên “✓ Task #8882…”. Gọi `SendMessage` tới `local_…`: "Thêm export CSV cho bảng
   thống kê… Báo lại Điều phối khi xong."
3. Báo người dùng:
   - `#8979 → ISX · isx-app · fix/8979-roomplan-scan-writes-scan-type · chuyển nhánh tại chỗ (repo không có phiên ghi, thư mục chính sạch) · app (bàn giao tay, kế hoạch P-20261125-a1b2) · brief ở khối dưới`
   - `#8882 → gửi vào phiên “✓ Task #8882: thống kê dung lượng…”`
