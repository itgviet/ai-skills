---
name: feature-spec
description: "Dùng khi bắt đầu một tính năng/màn hình/module mới, thay đổi kiến trúc, có migration DB, hoặc mở rộng scope cần đặc tả trong docs/specs/<app_id>/; cả khi code đã lệch khỏi spec cần cập nhật lại. Dùng cả khi người dùng chỉ nói \"làm tính năng X\", \"lên kế hoạch cho...\" mà phạm vi vượt vài file. Sửa bug hoặc chỉnh nhỏ → quick-fix."
metadata:
  version: "2.1.0"
  author: "itgviet"
  last_updated: "2026-12-13"
---

# SKILL: Universal Feature & Architecture Specification & Execution Protocol (`feature-spec`)

Quy trình cho thay đổi lớn: tính năng/màn hình/module mới, thay đổi kiến trúc, DB migration, refactor phức tạp hoặc tác động > 5 file. Gồm hai phần: **tạo đặc tả** (requirements → design → tasks) và **thực thi đặc tả** (chạy task → cổng kiểm thử → tự audit → bàn giao).

## Gotchas

- **Vị trí spec:** `docs/specs/<app_id>/requirements.md`, `design.md`, `tasks.md` trong repo dự án (RULE-SDD-001). Không dùng `.kiro/specs/` hay `spec/` như bản cũ của skill này. Nếu CLAUDE.md/AGENTS.md của dự án quy định chỗ khác thì theo dự án.
- **Spec là tài liệu sống:** mỗi khi code thay đổi so với spec (mở rộng scope, đổi schema, thêm API), cập nhật ngược `requirements.md` → `design.md` → `tasks.md`. Bàn giao mà spec chưa khớp code bị tính FAIL quality gate (RULE-SDD-001). Thay đổi cấu trúc lớn thì cập nhật cả `SYSTEM_ARCHITECTURE_AND_USER_GUIDE.md`/`README.md` của dự án.
- **Task ≤ 4 giờ**, mỗi task có AC kiểm thử được, liệt kê file cần sửa và phụ thuộc (RULE-PM-001, learned_patterns RULE-003).
- **UI ID:** mọi màn hình, nút, input chính có `id`/`data-testid` theo tiền tố `screen-*`, `tab-*`, `modal-*`, `sheet-*`, `btn-*`, `input-*`... (RULE-UI-002). Dự án nhiều màn hình duy trì `docs/specs/<module>/ui_screen_registry.md`.
- **ADR:** thay đổi tech stack, schema hoặc thư viện lõi thì ghi ADR (RULE-ENG-001).
- **Không thêm dependency mới** khi người dùng chưa đồng ý; ưu tiên thư viện đã có trong `package.json`/`pyproject.toml`/`build.gradle`..., vì mỗi dependency mới là chi phí bảo trì và rủi ro bảo mật lâu dài.
- **Branch:** mỗi tính năng một nhánh `feat/<ticket-id>-<topic>` tách từ base mới nhất (RULE-GIT-001).

## Chọn quy trình

| Tiêu chí | `quick-fix` | `feature-spec` |
| :--- | :--- | :--- |
| Phạm vi | 1–5 file | > 5 file / nhiều module |
| Bản chất | Fix bug, UI nhỏ, refactor đơn lẻ | Tính năng, màn hình, module mới; refactor lớn |
| DB & schema | Không đổi | Có migration |
| API | Giữ nguyên | API mới hoặc breaking |

**Mức giữa — spec gọn:** việc khoảng 5–10 file, một module, không migration, không breaking API (ví dụ thêm một bộ lọc, một màn hình phụ dùng lại dữ liệu có sẵn) → chỉ viết **một** file `docs/specs/<app_id>/<topic>.spec.md` gồm: Mục tiêu (1–2 câu) · Ngoài phạm vi · AC Given-When-Then · Ràng buộc chung · Bảng task (scope lock + Interfaces) · Ma trận AC → test. Vẫn qua Gate 1 và cổng kiểm thử như bản đầy đủ; bỏ `design.md` riêng và Builder check. Trong lúc làm phát sinh migration, API mới hoặc vượt ~10 file → dừng, nâng lên bộ 3 file đầy đủ. Vì sao: không có mức này thì việc tầm trung hay bị nhét vào quick-fix rồi vượt scope.

Thao tác chạm dữ liệu thật, deploy production, auth hoặc thanh toán → chạy `production-safety-guardrail` trước.

## Phần A — Tạo đặc tả

### Giai đoạn 1: Requirements
Yêu cầu mập mờ hoặc có nhiều hướng: dừng và hỏi người dùng 1–3 câu trắc nghiệm, mỗi câu có phương án `(Recommended)`, vì spec viết trên giả định sai sẽ kéo sai cả design và tasks.
Tạo `docs/specs/<app_id>/requirements.md` theo mẫu `assets/requirements.md` (đọc mẫu khi bắt đầu giai đoạn này). Phải có: in/out of scope, FR/NFR, trạng thái UI, AC dạng Given-When-Then.

### Giai đoạn 2: Technical Design
Đọc code hiện có trước khi thiết kế và ghi các file đã đọc vào mục Codebase Audit — thiết kế không dựa trên code thật thường đụng pattern sẵn có. Kiểm tra dependency manifest để tái sử dụng.
Tạo `design.md` theo mẫu `assets/design.md`: kiến trúc & data flow, schema + migration/rollback, state machine, API contract (khớp interface client sau khi API client tự transform), localization key, error/edge case.

### Giai đoạn 3: Execution Task Plan
Tạo `tasks.md` theo mẫu `assets/tasks.md`: bảng task có checkpoint và scope lock theo file, ma trận truy vết AC → task → test. Ngoài ra:
- **Ràng buộc chung:** chép nguyên văn các giá trị từ spec (giới hạn, định dạng, mã lỗi, quyền) lên đầu file, vì người làm task thường chỉ đọc task của mình.
- **Interfaces mỗi task:** task nhận gì (hàm/API/type của task trước, kèm signature) và trả ra gì cho task sau. Task sau ghép vào task trước lệch tên/kiểu là lỗi hay gặp nhất khi chia nhỏ.
- **Review Focus:** 3–5 loại input dễ gây lỗi mà chưa task nào test (số âm, chuỗi rỗng, hai thiết bị cùng sửa, mất mạng giữa chừng...); gán mỗi loại vào một task có test.
- **Kiểm độ dài:** plan dài hơn cả code nó mô tả nghĩa là đang viết code trong plan; chỉ ghi code khi signature và test chưa đủ xác định thuật toán.

### Builder check (trước Gate 1)
Giao `requirements.md` + `design.md` + `tasks.md` cho một subagent mới (không có lịch sử hội thoại), dặn nó đóng vai người sẽ code và liệt kê mọi câu hỏi phải hỏi mới làm được. Chia câu hỏi thành ba loại:
- **Đã có trong spec:** spec viết chưa rõ → sửa câu chữ.
- **Nhỏ:** tự quyết, ghi vào spec kèm "(quyết định của agent)".
- **Của người dùng:** gom lại hỏi một lần ở Gate 1.

### 🛑 Gate 1: Người dùng duyệt
Trình bày tóm tắt ba file (kèm các câu hỏi loại "của người dùng") và chờ người dùng duyệt rồi mới sang Phần B, vì đây là điểm rẻ nhất để đổi hướng.

## Phần B — Thực thi đặc tả

### Giai đoạn 4: Chạy từng task
Vòng lặp: chọn task → đánh dấu `in_progress` → sửa code trong scope lock → chạy cổng kiểm thử → fail thì sửa và chạy lại → pass thì đánh dấu `completed` và commit → tới checkpoint thì dừng báo cáo.

Cổng kiểm thử sau mỗi task: build/type-check, lint, unit/regression test của stack. Ưu tiên script có sẵn trong dự án (`package.json`, `Makefile`, CI); bảng lệnh theo stack nằm ở skill `quick-fix` (Phase 5). Không đánh dấu xong khi chưa chạy (learned_patterns RULE-001); loại bằng chứng cần cho từng khẳng định: bảng "Bằng chứng trước khi nói xong" của `dev-executor`.

Khi chạy nhiều task trong một phiên dài (hoặc giao cho subagent):
- **Ghi commit BASE** trước khi bắt đầu mỗi task; review và diff lấy từ `git diff <BASE>..HEAD`, không dùng `HEAD~1` (bỏ sót commit khi task có nhiều commit).
- **Sổ tiến độ** `docs/specs/<app_id>/progress.md` (thêm vào `.gitignore` nếu dự án không muốn commit): dòng đầu ghi đường dẫn `tasks.md`, mỗi task một dòng `T-xx · BASE · trạng thái · commit`. Ngữ cảnh bị nén hoặc mở phiên mới thì đọc file này trước, vì không có nó agent hay làm lại task đã xong.
- **Quyết định thay vì dừng:** chỗ mơ hồ nhỏ trong task thì tự quyết và ghi vào sổ `Quyết định: <gì> — <vì sao> — <giá nếu sai>`. Chỉ dừng hỏi khi việc không hoàn tác được, chạm bảo mật/dữ liệu thật, tác động ra ngoài (push, deploy, gửi tin), hoặc spec sai tới mức không làm tiếp được.
- **Subagent làm task:** đưa nó phần đầu `tasks.md` (ràng buộc chung) + đúng task của nó, không dán lịch sử các task trước. Nhận kết quả thì đọc diff và chạy lại test, không tin báo cáo.
- **Chọn model theo vai trò (RULE-PERF-001), luôn ghi rõ `model` khi gọi subagent** — bỏ trống thì nó dùng model của phiên chính, thường là model đắt nhất:
  | Vai trò | Model |
  | :--- | :--- |
  | Tìm kiếm, đọc file/trang web, tóm tắt, việc theo khuôn (đổi tên hàng loạt, thêm i18n key) | rẻ nhất (`haiku`) |
  | Làm một task đã có spec rõ, viết test | trung bình (`sonnet`) |
  | Builder check, review cuối cả nhánh, bug khó nhiều tầng | mạnh nhất (kế thừa phiên chính) |
  Task fail 2 lần ở model rẻ → nâng một bậc thay vì chạy lại y nguyên.

### Giai đoạn 5: Tự audit trước khi báo cáo
- [ ] Đáp ứng đủ FR, NFR, AC trong `requirements.md`.
- [ ] Mọi text hiển thị qua localization key; đủ trạng thái Loading/Empty/Error.
- [ ] Không phá API cũ, dữ liệu DB hiện có hay module khác.
- [ ] Không còn file debug, secret hardcode; code khớp `design.md`.
- [ ] Spec đã đồng bộ ngược với code (xem Gotchas).

### Giai đoạn 6: Bàn giao
Báo cáo theo mẫu `assets/delivery.md` (5 góc nhìn + hướng dẫn kiểm thử thủ công) và chờ người dùng xác nhận.
