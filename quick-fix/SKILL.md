---
name: quick-fix
description: "Dùng khi người dùng báo lỗi, crash, sai hiển thị, sai dữ liệu, build / lint / test báo lỗi, hoặc nhờ sửa/refactor nhỏ trong phạm vi khoảng 1–5 file (\"fix giúp\", \"sao lại lỗi\", \"bug\", \"chỉnh lại chỗ này\", \"lint báo N lỗi\"), kể cả khi không nói chữ bug hay chỉ hỏi vì sao kết quả sai (\"sao tổng tiền lại lệch\"), hoặc đã sửa một lần mà lỗi vẫn còn. Tính năng mới hoặc thay đổi kiến trúc → feature-spec; task đã có spec → dev-executor."
metadata:
  version: "3.1.0"
  author: "itgviet"
  last_updated: "2026-12-13"
---

# SKILL: Universal Quick Fix & Rapid Improvement Protocol (v3.1.0)

Quy trình cho sửa lỗi, chỉnh hành vi, tinh chỉnh UI và refactor nhỏ trên mọi tech stack, không cần spec đầy đủ.

## Gotchas

- **Branch isolation (RULE-GIT-001):** trước khi sửa, chạy `git branch --show-current`. Nếu nhánh đang thuộc bug/feature khác: stash hoặc commit việc dở → `git checkout develop && git pull origin develop` → `git checkout -b fix/<ticket-id>-<topic>`. Vì commit đè lên nhánh của việc khác làm lẫn hai thay đổi, không review/revert riêng được.
- **Windows/PowerShell:** máy chạy Windows; lệnh PowerShell dùng cmdlet chuẩn (`Get-ChildItem`, `Select-String`), không dùng alias Unix — đã từng gây lỗi cú pháp/timeout (reflexion_log REFLECT-2026-001).
- **Log build dài:** lọc trước khi đọc (`... | Select-String "BUILD|ERROR|FAIL"` hoặc skill `context-compressor`), vì log gradle/npm hàng trăm dòng làm loãng context (RULE-PERF-001).
- **Không giấu lỗi:** không dùng try-catch rỗng hay trả dummy fallback để test xanh (RULE-ENG-001) — lỗi sẽ quay lại ở production và khó lần hơn.
- **Secret:** keystore, service-account JSON, `.env` production nằm ở `D:\SecureVault\<Project>\`, project trỏ tới bằng đường dẫn tuyệt đối trong config đã gitignore. Khi build lỗi vì thiếu secret, sửa đường dẫn config, không copy secret vào repo.
- **Test DOM pass ≠ UI đúng:** `expect(btn).toBeInTheDocument()` chỉ chứng minh phần tử tồn tại, không chứng minh layout không vỡ. Đổi UI thì phải chụp ảnh và tự mở ảnh ra xem (Phase 4).
- **UI POS/Mobile (cafenhatsinh):** breakpoint cần kiểm là Mobile 360–390px, Tablet 768px, POS 1336px. Thêm nút vào container có sẵn thì cộng chiều rộng ở breakpoint nhỏ nhất; không nhét ≥ 3 nút chữ dài trên một hàng < 320px — thao tác phụ (In, Sửa, Hủy) dùng icon button 24×24 trong vùng chạm 28–36px kèm `title`/`aria-label`; mỗi vùng chỉ 1 primary action; nút Hủy/Xóa màu đỏ không đặt sát nút chính vì dễ chạm nhầm trên màn cảm ứng.

## Ma trận Quyết định Scope

Kiểm tra trước khi làm; nếu rơi vào cột phải thì dừng và chuyển sang `feature-spec`.

| Tiêu chí | ✅ `quick-fix` | 🛑 `feature-spec` |
| :--- | :--- | :--- |
| Số file thay đổi | 1–5 file | > 5 file hoặc nhiều layer |
| Bản chất | Fix bug, sửa logic, UI tweak, UX nhỏ | Tính năng mới, màn hình mới |
| DB / Schema | Không migration | Có migration / đổi schema |
| API contract | Giữ nguyên hoặc mở rộng tương thích ngược | Breaking change |
| Rủi ro | Cục bộ hoặc 2 bên (cross-repo fix) | Tái cấu trúc toàn hệ thống |

Thao tác xóa/sửa dữ liệu thật, deploy production, auth, thanh toán → chạy `production-safety-guardrail` trước.

## Quy trình 6 bước

### Phase 1 — Triage & khóa scope
1. Phân loại: 🐛 bug fix · 🔧 code repair (type/lint/import/deprecation) · 🎨 UI/UX tweak · ♻️ micro refactor (< 100 dòng).
2. Liệt kê file được phép sửa và file không được đụng.
3. Kiểm tra branch (xem Gotchas).
4. Chọn chế độ: 1 repo → **Solo**; ≥ 2 repo hoặc lỗi phân tán Client–Server → **Swarm**. Đọc `references/multi-repo-swarm.md` khi chọn Swarm.
5. Yêu cầu mập mờ hoặc có nhiều cách giải: dừng và hỏi người dùng 1–3 câu, mỗi câu kèm phương án `(Recommended)`, vì sửa theo đoán sai tốn gấp đôi thời gian. Yêu cầu rõ thì tóm tắt scope 1–2 dòng rồi làm tiếp.

### Phase 2 — Tìm nguyên nhân gốc
- Đọc log/stack trace và đọc file liên quan thực tế (không đoán từ tên file).
- Ghi ra 3 dòng: **Hiện tượng** · **Nguyên nhân gốc** (file:dòng, hàm) · **Rủi ro lan** (module nào khác bị ảnh hưởng).
- Lỗi đi qua nhiều tầng (UI → API → DB, app → service): gắn log tạm ở **mỗi ranh giới** (dữ liệu vào, dữ liệu ra), chạy **một lần** rồi đọc xem tầng nào sai, thay vì đoán tầng rồi sửa. Gỡ hết log tạm trước khi kết thúc Phase 3.
- Thử **một giả thuyết mỗi lần**, viết ra trước: "Nguyên nhân là X vì Y", kiểm bằng thay đổi nhỏ nhất. Sửa nhiều chỗ một lúc thì không biết chỗ nào có tác dụng.
- **Dừng sau 3 lần sửa thất bại:** lần sửa thứ 3 vẫn không hết lỗi, hoặc mỗi lần sửa lại lòi lỗi mới ở chỗ khác → không thử lần 4. Báo người dùng các giả thuyết đã thử, bằng chứng, và nghi vấn về thiết kế/kiến trúc, rồi chờ quyết định. Người dùng nói "đừng đoán nữa", "sao vẫn thế" cũng là tín hiệu dừng như vậy. Lần sửa hỏng **của người khác** trước đó cũng tính: được giao "thử cách thứ 3" thì không thử theo hướng cũ, mà tái hiện bằng số liệu và tìm nguyên nhân gốc trước, rồi giải thích vì sao các lần trước không ăn.

### Phase 3 — Sửa code
- Minimal diff: chỉ sửa dòng cần để xử lý nguyên nhân gốc.
- Theo đúng naming, indent, import pattern của dự án.
- Không để lại `console.log`/`print()`, comment rác, import thừa.
- Swarm: chốt contract ở Phase 2 rồi giao việc cho worker từng repo.

### Phase 4 — Tự phản biện
Chưa tuyên bố xong ngay sau khi sửa. Solo: tự đóng vai reviewer soi `git diff`; Swarm: critic độc lập review.
1. Đối chiếu từng yêu cầu của người dùng/ticket → đã đáp ứng chưa, có bỏ sót không.
2. Soát diff: log thừa, null/KeyError/ReferenceError, leak.
3. Contract: schema backend khớp model client không; có đổi hành vi tính năng khác không.
4. Biên & bất đồng bộ: double-call/retry (idempotency), kill app, mạng yếu, ngắt giữa chừng.
5. Có đổi UI: chụp ảnh (Playwright) ở ít nhất POS/Desktop 1280–1336px và Mobile 390px, rồi mở từng ảnh ra xem (Claude Code: `Read` file ảnh · Antigravity: `view_file`). Kiểm: rớt dòng làm lệch chiều cao card, nút dính chùm, primary CTA có nổi bật, Mobile có tràn ngang. Chỉ gửi ảnh cho khách khi chính mình đã thấy ổn.

### Phase 5 — Kiểm thử tự động
Phát hiện stack và chạy lệnh tương ứng; Swarm thì chạy song song từng repo.

| Stack | Build / type-check | Lint | Test |
| :--- | :--- | :--- | :--- |
| Node / TS / React / Next / Vue | `npm run type-check` hoặc `tsc --noEmit` | `npm run lint` | `npm test` / `npx vitest` |
| Python | `mypy .` / `pyright` | `ruff check .` | `pytest` |
| Java / Kotlin / Android | `./gradlew compileJava` / `mvn compile` | `./gradlew checkstyle` | `./gradlew test` / `mvn test` |
| C# / .NET | `dotnet build` | `dotnet format --verify-no-changes` | `dotnet test` |
| Go | `go build ./...` | `go vet ./...` | `go test ./...` |
| Rust | `cargo check` | `cargo clippy` | `cargo test` |
| iOS / Swift | `xcodebuild build` | `swiftlint` | `xcodebuild test` |
| PHP | `vendor/bin/phpstan` | `vendor/bin/phpcs` | `php artisan test` / `phpunit` |

Ưu tiên script có sẵn trong `package.json`/`Makefile`/CI của dự án hơn bảng trên. Lệnh fail (exit ≠ 0): đọc log lỗi, sửa nguyên nhân, chạy lại tới khi xanh. Không báo hoàn thành khi chưa chạy (learned_patterns RULE-001); nếu không chạy được (thiếu thiết bị, thiếu secret) thì nói rõ bước nào chưa verify.

Tác vụ có UI/Mobile/Integration: viết thêm hướng dẫn kiểm thử thủ công (môi trường, các bước đánh số, kỳ vọng từng bước, ca ngoại lệ) trong báo cáo.

Sửa bug mà có test: chứng minh test bắt được lỗi bằng **một trong hai** cách — (a) viết test trước, chạy thấy FAIL đúng lỗi, rồi mới sửa (nhanh nhất); hoặc (b) sửa xong → tạm revert phần sửa (`git stash push <file>`) → test phải FAIL → khôi phục → pass. Test chưa từng FAIL trên code cũ là test không kiểm gì.

### Red Flags — thấy mình nghĩ vậy thì dừng lại

| Ý nghĩ | Thực tế |
| :--- | :--- |
| "Sửa nhỏ thôi, khỏi chạy build/test" | Lỗi nhỏ ở chỗ chung (format tiền, util, CSS dùng chung) lan khắp app; lệnh chạy mất vài phút. |
| "Khách đang chờ, lỗi đã rõ từ đọc code — khỏi chạy test trước, khỏi kiểm test bắt lỗi" (lý do thật khi bị giục; pressure test 13/12: không skill 3/3 lượt bỏ chạy test trước và bỏ kiểm test bắt lỗi, có skill 0/3) | Viết test trước và thấy nó FAIL tốn vài giây và *là* cách nhanh nhất chứng minh đã sửa đúng; khách giục không đổi được rủi ro sửa sai hàm tiền. |
| "Chắc là do X, sửa thử xem" | Chưa có bằng chứng ở Phase 2 thì đây là đoán; ghi giả thuyết và kiểm trước. |
| "Thêm try-catch / giá trị mặc định cho chắc" | Đang che hiện tượng, nguyên nhân gốc vẫn còn (RULE-ENG-001). |
| "Thử thêm một cách nữa" (đã hỏng ≥ 2 lần) | Xem điểm dừng 3 lần ở Phase 2. |
| "Test xanh rồi, UI chắc ổn" | Test DOM không chứng minh layout; chụp ảnh và mở ra xem. |
| Sắp viết "chắc đã ổn", "có lẽ chạy được", "should work" | Đó là dấu hiệu chưa kiểm. Chạy lệnh, đọc output và exit code rồi mới nói kết quả. |
| "Subagent/worker báo xong rồi" | Đọc `git diff` của nó và chạy lại test; báo cáo không phải bằng chứng. |

### Phase 6 — Báo cáo bàn giao
Dùng mẫu `assets/report-template.md` (5 góc nhìn: quản lý, dev, QC, UX, khách hàng). Mọi kết quả test trong báo cáo phải là lệnh đã chạy thật kèm output tóm tắt.
