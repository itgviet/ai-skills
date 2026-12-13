---
name: techlead-auditor
description: "Dùng khi review code trước khi merge hoặc release theo tiêu chuẩn tech lead ITGViet (bảo mật, hiệu năng, kiến trúc, test, đúng ticket/spec), hoặc khi nhận góp ý review từ đồng nghiệp, khách, bot hay /code-review và phải quyết định sửa hay phản biện. Dùng khi người dùng nói \"review giúp\", \"audit code\", \"merge được chưa\", \"reviewer bảo...\", \"sửa theo comment PR\". Chỉ cần tìm bug nhanh trên diff → /code-review."
metadata:
  version: "1.1.0"
  last_updated: "2026-12-13"
---

# Tech Lead Auditor: Code Review & Security Gate

Review độc lập trước khi merge hoặc release, theo tiêu chuẩn tech lead của RULE-ENG-001. Người dùng khắt khe về performance, security và độ sạch của code; báo cáo ngắn, đi thẳng vào vấn đề, mỗi phát hiện có dẫn chứng file:dòng.

## Gotchas

- **Phạm vi review là diff thật:** lấy bằng `git diff <base>...HEAD` (hoặc diff của PR), đọc thêm code xung quanh khi cần ngữ cảnh. Không review theo trí nhớ hay theo mô tả PR.
- **Bắt buộc soát OWASP Top 10 và vòng lặp O(N²)** trước khi duyệt (learned_patterns RULE-002) — đây là yêu cầu cố định của người dùng, không bỏ qua dù diff nhỏ.
- **Secret:** keystore, service-account JSON, `.p12`/`.pem`, `.env` production chỉ được nằm ở `D:\SecureVault\<Project>\`, repo trỏ tới bằng đường dẫn tuyệt đối trong config đã gitignore. Thấy secret trong diff hoặc git history → đánh **D**, dừng, báo người dùng file + commit; xóa ở commit sau không xóa được khỏi history, việc rewrite history và rotate key là quyết định của người dùng.
- **File không được commit:** `.env`, `out/`, `dist/`, `.firebase/`, `node_modules/`, file build/cache (RULE-GIT-001).
- **Nhánh lẫn việc:** một nhánh chứa thay đổi không liên quan tới ticket của nó là lỗi quy trình (RULE-GIT-001) — yêu cầu tách nhánh, vì không revert/review riêng được.
- **Firestore rules / migration / auth / billing** trong diff: ghi rõ rủi ro dữ liệu thật và chuyển `production-safety-guardrail` trước khi deploy.
- **ADR:** diff đổi tech stack, schema DB hoặc thư viện lõi thì đề xuất ADR. Theo RULE-ENG-001 ADR nằm ở `docs/memory/adr/` của repo dự án đang review; nếu repo đã có thư mục ADR khác (`docs/adr/`, `adr/`) thì dùng thư mục có sẵn. Tên file `NNNN-<kebab-title>.md`, gồm: Bối cảnh · Quyết định · Phương án đã cân nhắc · Hệ quả.
- **Không báo pass khi chưa chạy:** nếu kết luận dựa trên test, chạy test/lint của dự án và ghi lệnh + kết quả; không chạy được thì ghi "chưa verify".

## Hai kết luận riêng

Review cho **hai** kết luận, viết tách nhau, vì code sạch vẫn có thể làm sai việc, và làm đúng việc vẫn có thể có lỗ hổng:

1. **Đúng việc chưa (spec/ticket):** đọc nguồn yêu cầu trước khi đọc diff: `docs/specs/<app_id>/requirements.md` (AC), ticket OneTech/Feedback Hub, hoặc mô tả người dùng giao. Với từng AC/ý yêu cầu: **Đạt** (chỉ ra file:dòng) · **Thiếu** · **Làm khác yêu cầu**. Ghi riêng phần **làm thừa** (thay đổi ngoài yêu cầu: refactor không ai xin, tính năng thêm, đổi file ngoài scope lock). Không có nguồn yêu cầu nào → ghi "không có spec/ticket để đối chiếu" thay vì bỏ qua.
2. **Chất lượng code:** Checklist 5 tầng bên dưới, chấm A–D.

Kết luận merge lấy mức nặng hơn của hai phần: thiếu một AC bắt buộc hoặc làm khác yêu cầu tối thiểu là **C**, dù chất lượng code đạt A.

## Checklist 5 tầng

Chỉ ghi phát hiện thật; không liệt kê mục "đạt" cho đủ.

1. **Bảo mật:** secret hardcode; injection (SQL/NoSQL/command); XSS; CSRF; thiếu kiểm quyền ở endpoint/rules; deserialization không an toàn; log lộ dữ liệu nhạy cảm.
2. **Hiệu năng & tài nguyên:** O(N²) trên tập dữ liệu có thể lớn; N+1 query; query không index; không đóng connection/stream/lock/listener.
3. **Kiến trúc:** trộn business logic với data access/UI; phụ thuộc ngược; trùng lặp code đã có helper.
4. **Xử lý lỗi:** try-catch rỗng, fallback giả che lỗi (RULE-ENG-001); thiếu log có cấu trúc.
5. **Test:** logic nghiệp vụ mới/sửa có test tương ứng; null/undefined và trường hợp biên.

## Thang điểm

| Điểm | Ý nghĩa | Quyết định |
| :---: | :--- | :--- |
| A | Không có vấn đề Critical/Major | Merge |
| B | Chỉ có Minor | Merge, sửa sau |
| C | Có Major (lỗi logic, perf rõ ràng, thiếu test cho logic quan trọng) | Sửa rồi review lại |
| D | Có Critical (lỗ hổng bảo mật, lộ secret, mất dữ liệu) | Chặn merge |

## Mẫu báo cáo

```markdown
## Code Review: <nhánh hoặc PR> — Điểm: <A|B|C|D> → <Merge | Sửa rồi review lại | Chặn merge>

**Phạm vi:** <base>...<head>, N file, +X/−Y dòng. **Đã chạy:** `<lệnh test/lint>` → <kết quả | chưa verify>

### 1. Đúng việc — nguồn: <requirements.md | ticket #… | không có spec/ticket để đối chiếu>
| AC / yêu cầu | Kết quả | Vị trí / ghi chú |
|---|---|---|
| AC-01 … | Đạt · Thiếu · Làm khác | `src/...:NN` |

**Làm thừa:** <không | file/thay đổi ngoài yêu cầu>

### 2. Chất lượng code — <A|B|C|D>
| # | Mức | Tầng | Vị trí | Vấn đề | Đề xuất sửa |
|---|---|---|---|---|---|
| 1 | Critical | Bảo mật | `src/api/user.ts:42` | Query nối chuỗi từ `req.query.id` | Dùng tham số hóa `db.query('... WHERE id = ?', [id])` |

**ADR cần viết:** <không | `docs/memory/adr/NNNN-<title>.md` — lý do>
**Ghi chú khác:** <tối đa 3 dòng>
```

## Khi nhận review (người khác review code của mình)

Áp dụng cho comment PR, góp ý của đồng nghiệp/khách, kết quả `/code-review` hay bot. Góp ý là giả thuyết cần kiểm, không phải lệnh.

1. **Đọc hết trước khi sửa.** Có ý nào chưa hiểu → hỏi lại những ý đó trước, chưa sửa ý nào, vì các ý thường liên quan nhau và sửa một nửa dễ phải làm lại.
2. **Kiểm từng ý với code thật:** đọc đúng file:dòng reviewer chỉ; tự hỏi: đúng với codebase này không, sửa có làm vỡ chỗ khác không, code hiện tại viết vậy có lý do không (xem `git log -L` / `git blame`), reviewer có đủ ngữ cảnh không (dự án Windows, POS, offline...).
3. **YAGNI:** reviewer đề nghị thêm tính năng/lớp trừu tượng "cho chuyên nghiệp" → grep xem có chỗ nào dùng thật không; không ai dùng thì đề nghị bỏ qua, kèm bằng chứng.
4. **Trả lời từng ý** một trong ba: *Đã sửa* (commit/file:dòng) · *Không sửa* (lý do kỹ thuật + bằng chứng) · *Cần người dùng quyết* (đánh đổi, ai chịu). Góp ý của **người dùng** thì làm theo sau khi hiểu; góp ý từ bên ngoài thì phải qua bước 2.
5. **Sửa từng ý một**, chạy test sau mỗi ý; không gom cả loạt rồi mới chạy.

Không viết "Bạn nói hoàn toàn đúng!", "Cảm ơn góp ý tuyệt vời" hay "Để tôi sửa ngay" trước khi kiểm: nói thẳng đã kiểm gì và sẽ làm gì. Phản biện sai thì sửa lại bằng một dòng nêu sự thật, không xin lỗi dài.
