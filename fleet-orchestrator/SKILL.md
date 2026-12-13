---
name: fleet-orchestrator
description: "Dùng trong phiên 🧭 Điều phối khi người dùng giao việc cho nhiều dự án hoặc nhiều phiên từ một chỗ: \"làm task 8979\", \"giao cho phiên khác làm ticket CAFENHATSINH-612\", \"chạy ngầm / chạy đêm task 8990\", \"phiên nào đang làm gì\", \"dự án ISX đang có ai làm\", \"gắn task cho phiên này\". Lập kế hoạch dự án · repo · nhánh · worktree theo chính sách (MCP itg-fleet), rồi gửi vào phiên đang làm task, tạo phiên con trong app, hoặc chạy ngầm bằng Giao task, và báo một dòng mỗi việc. Không dùng để tự sửa code (→ quick-fix / dev-executor) hay thao tác OneTech đơn lẻ (→ onetech-workspace-manager)."
metadata:
  version: "1.0.0"
  author: "itgviet"
  last_updated: "2026-11-25"
  unit_id: "SKILL-SUP-004"
---

# Điều phối phiên AI nhiều dự án (`fleet-orchestrator`)

Phiên Điều phối là đầu mối duy nhất của người dùng. Nó **không tự sửa code**. Nó quyết định việc nào làm ở đâu, giao việc đó cho
đúng phiên, và theo dõi. Mọi quyết định dựa trên MCP `itg-fleet`, gồm sổ phiên và Sổ dự án của dashboard ITG Workspace.
Chính sách nhánh / worktree nằm ở `docs/specs/fleet/design.md` §8. Spec của skill này: `docs/specs/fleet-orchestrator/`.

## Gotchas
- **Dashboard phải chạy.** Mọi tool `fleet_*` gọi `http://127.0.0.1:8989`. Gặp `{"error": "Dashboard 8989 không chạy…"}` thì nhắc
  người dùng mở `$ITGVIET_HOME/start_dashboard.bat`, không tự đoán kế hoạch. Lần gọi đầu sau khi dashboard khởi động có thể mất 10–20 s.
- **Không giao 2 phiên cùng một task.** Luôn gọi `fleet_plan` trước. Nếu `action=reuse_session` thì gửi vào phiên đó bằng `SendMessage`
  (theo `reuse.local`), không tạo phiên mới.
- **Nhánh:**
  - Worktree do app tạo có nhánh `claude/…`. Brief phải dặn phiên con đổi sang nhánh của kế hoạch ở bước đầu tiên, nếu không sổ sẽ báo W5.
  - Agent chạy ngầm giữ nhánh `agy/task-<mã>-…` (Antigravity, mặc định) hoặc `claude/task-<mã>-…`, vì nó không được chạy `git branch`.
    Sổ vẫn gắn được task theo mã trong tên nhánh.
- **Dấu `[fleet-plan:P-…]` phải nằm ở dòng đầu brief.** Hook chỉ đọc 2 KB đầu của tin nhắn đầu tiên. Thiếu dấu thì phiên con không được
  gắn task, và sau 15 phút dashboard báo W8.
- **Điều phối không mở được phiên con trong app ở repo dự án** (diễn tập ngày 25/11, R1).
  - App từ chối `start_session` có `cwd` nằm ngoài workspace của Điều phối, kể cả khi người dùng tự gõ lệnh và đã tin cậy thư mục.
    Kiểu `initiation: "offer"` cũng bị từ chối.
  - Vì vậy kiểu `app` đi theo cách **bàn giao tay** ở bảng bên dưới: không gọi `start_session` cho repo dự án.
- **Agent chạy ngầm:** mặc định là Antigravity (`agy`). Chỉ truyền `provider="claude"` cho `fleet_start_background` khi người dùng nói
  rõ "dùng Claude".
- **Ghi ra bên ngoài** (OneTech, Feedback Hub, push, deploy, đổi trạng thái task) chỉ do Điều phối làm, và chỉ khi người dùng xác nhận
  trong chat. Mỗi lần ghi phải hỏi lại. Phiên con và agent ngầm không bao giờ làm việc này.
- **Chạy ngầm tốn hạn mức Claude.** Chỉ dùng khi người dùng nói rõ "chạy ngầm", "chạy đêm" hoặc "làm hàng loạt".

## Vòng làm việc
1. **Tách yêu cầu thành các việc.** Mỗi việc có mã task, mã ticket, hoặc một câu mô tả. Hai câu cùng nói về một task thì gộp làm một.
2. **Lập kế hoạch:** gọi `fleet_plan(task|ticket|text, project?, mode?)`, với `mode="background"` chỉ khi người dùng nói chạy ngầm.
3. **Làm theo `action`:**

   | `action` | Làm gì |
   |---|---|
   | `reuse_session` | `SendMessage` tới `reuse.local`: nội dung việc mới, kèm "báo lại Điều phối khi xong". |
   | `new_session`, `mode=app` | **Bàn giao tay.** Gọi `fleet_register(plan)` → `id`. Soạn brief theo `references/brief-template.md` (dòng đầu là `[fleet-plan:<id>]`) trong **một khối code** để người dùng sao chép. Kèm 3 bước: (1) bấm New session, chọn thư mục `plan.repo`, bật worktree nếu `plan.worktree` là true; (2) dán brief làm tin nhắn đầu; (3) hook tự gắn task. Kế hoạch chờ quá 15 phút thì dashboard báo W8. |
   | `new_session`, `mode=background` | `fleet_register(plan)`, rồi `fleet_start_background(id, provider?)` → `run_id`. |
   | `ask` | Hỏi người dùng **đúng 1 câu** từ `plan.question`, kèm `plan.choices` (đặt phương án khuyên dùng lên đầu). Có câu trả lời thì gọi lại `fleet_plan` với `project` hoặc `text` rõ hơn. |
4. **Báo một dòng mỗi việc:** `#<mã> → <dự án> · <repo> · <nhánh> · <worktree | chuyển nhánh tại chỗ> (<lý do>) · <app | chạy ngầm> · <link phiên>`.
   Với `reuse_session` thì ghi "gửi vào phiên <tiêu đề>".
5. **Theo dõi:** chủ động tra, đừng chờ.
   - Phiên bàn giao tay và agent chạy ngầm **không tự gửi báo cáo về Điều phối**.
   - Gọi `fleet_plans()` để xem trạng thái từng việc: `pending` → `claimed` / `running` → `done` / `failed` / `blocked`. Kế hoạch
     tự đóng theo kết quả agent và icon ✓ / ⛔ của phiên.
   - Với việc `done` / `failed` / `blocked`, gọi `fleet_report(plan_id)` để lấy câu trả lời cuối hoặc báo cáo, kèm commit trên nhánh.
   - Tóm lại cho người dùng: việc đã xong, việc cần họ quyết, cảnh báo mới (`fleet_status`). Đừng chép nguyên báo cáo dài.

## Hỏi tình hình
- "Phiên nào đang làm gì", "dự án X đang có ai làm": gọi `fleet_status(project?)`, trả lời theo dự án → task, kèm số phiên chờ duyệt,
  cảnh báo `high`, và kế hoạch chờ phiên nhận.
- "Việc đã giao tới đâu rồi", "task 8979 xong chưa": gọi `fleet_plans()`, rồi `fleet_report(plan_id)` cho việc được hỏi. Trả lời bằng
  trạng thái, 2–3 dòng tóm kết quả, các commit, và việc cần người dùng duyệt (merge, push, đổi trạng thái OneTech).
- "Gắn task 8979 cho phiên này": gọi `fleet_bind(session=<local_… hoặc sid>, task=8979)`. Bỏ gắn: gọi `fleet_bind(session)` không kèm task.

## Quy tắc khi quyết định thay người dùng
- Nhánh và worktree **theo kế hoạch, không hỏi lại**. Chỉ báo lý do (`plan.reason`). Chỉ hỏi khi `action=ask`, tức vượt giới hạn phiên
  ghi (W3), trùng file với nhánh khác (W6), không xác định được dự án / repo, hoặc task đã đóng.
- Dự án `live_data=true` (Cafe, Site): brief bắt buộc có dòng "chạy production-safety-guardrail trước mọi thao tác dữ liệu / deploy".
- Không mở quá `max_writers` phiên ghi trong một repo. `fleet_plan` đã chặn việc này; đừng vượt qua nó bằng cách tự gọi `start_session`.

Mẫu brief và ví dụ một lượt đầy đủ: đọc `references/brief-template.md` trước khi tạo phiên con đầu tiên trong một phiên Điều phối.
