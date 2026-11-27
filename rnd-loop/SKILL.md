---
name: rnd-loop
description: "Quy trình R&D chung cho mọi dự án: charter → baseline → giả thuyết → thí nghiệm → cổng chống hồi quy → registry → report → retro, kèm evaluator mẫu cho 3 loại task (đo chất lượng so với đáp án, dự đoán so với đáp án người dùng xác nhận, tốc độ với output không đổi). Dùng khi người dùng yêu cầu R&D, nghiên cứu, thử nghiệm, tối ưu/cải thiện một thuật toán hoặc chất lượng (độ chính xác, tốc độ, chất lượng output), kiểm tra một tool dự đoán có đúng với kết quả thật không, đánh giá 'đã đủ tốt chưa', so sánh phương án, đưa một dự án mới vào vòng R&D, hoặc hỏi lịch sử/tiến độ một task R&D. Có registry lịch sử, lab notebook, dashboard và playbook bài học dùng chung."
compatibility: "Cần Python 3.11+ (chỉ stdlib)."
metadata:
  version: "1.4.0"
  last_updated: "2026-11-27"
---

# rnd-loop — Quy trình R&D chung, tự cải thiện

Mỗi task R&D có cách đo và cách report riêng, nhưng **đi qua cùng một vòng**. Phần riêng của task nằm trong
**charter + evaluator** của dự án; phần chung (vòng lặp, cổng, lịch sử, dashboard, playbook) nằm trong skill này.

```mermaid
flowchart LR
  C[0 Charter + evaluator] --> B[1 Baseline] --> H[2 Giả thuyết] --> X[3 Thí nghiệm] --> G{4 Cổng}
  G --> R[(5 Registry + notebook)] --> P[6 Report] --> T[7 Retro]
  T -.lần sau.-> H
  T -.bài học chung.-> S[playbook dùng chung / đề xuất sửa skill]
```

## Vị trí (dùng chung Gemini + Claude, mọi dự án)

| Thứ | Đường dẫn |
|---|---|
| Script | `<skill-dir>/scripts/rnd.py` — Claude: `~/.claude/skills/rnd-loop/scripts/rnd.py`, Gemini: `~/.gemini/config/skills/rnd-loop/scripts/rnd.py`, gốc: `$ITGVIET_HOME/skills/rnd-loop/scripts/rnd.py` (`$ITGVIET_HOME` = thư mục gốc ITGVietAssistant; `rnd.py playbook` tự tìm khi biến này chưa đặt) |
| Playbook chung mọi dự án | `rnd.py playbook` in ra đường dẫn và nội dung (`$ITGVIET_HOME/memory/rnd_playbook.md`) |
| Dữ liệu task (trong repo dự án, git-tracked) | `rnd/<task>/charter.toml`, `eval.py`, `registry.jsonl`, `notebook.md`, `runs/`, `reports/`, `oracle/`; `rnd/_lib/rnd_eval.py`; `rnd/dashboard.html` |

Script chỉ dùng stdlib, Python ≥ 3.11. Chạy từ gốc repo dự án (hoặc thư mục con bất kỳ). Dưới đây `rnd.py` = đường dẫn script ở trên.

## Bắt đầu ở một dự án mới (10 phút)

1. `rnd.py playbook` — đọc bài học chung, nói rõ áp dụng mục nào.
2. Chọn loại task (bảng dưới), rồi `rnd.py init <task> --type metric|oracle|perf`. Lệnh tạo charter, notebook,
   `rnd/<task>/eval.py` từ mẫu và chép `rnd/_lib/rnd_eval.py` (thư viện evaluator) vào dự án, để dự án tự chạy được
   khi không có skill và không đổi khi skill đổi (`--refresh-lib` để cập nhật bản chép).
3. Điền charter **cùng người dùng** (câu hỏi, case, metric, constraint) và phần `measure()` / `predict()` của `eval.py`.
4. `rnd.py check <task>` cho tới khi `ok`. Rồi `rnd.py run <task> --kind baseline -H "trạng thái hiện tại"`.

| Loại | Dùng khi | Evaluator đo gì | Cổng mặc định |
|---|---|---|---|
| `metric` | Chất lượng đo được so với một tham chiếu (sai số mm, IoU, số kích thước đúng…) | `errors(truth, pred)`: n, mae, rmse, p95, max | metric theo case, tolerance = nhiễu đo |
| `oracle` | Tool **dự đoán nhãn** cho từng phần tử và chỉ người / hệ thống thật biết đáp án (phần mềm hãng, chuyên gia) | `classification(truth, pred, positive=)`: accuracy, recall theo nhãn, false positive / negative | accuracy = 1.0 trên mọi case đã xác nhận |
| `perf` | Nhanh hơn / nhẹ hơn với output giữ nguyên | thời gian trung vị, độ dao động, tải máy, hash output | `time_s` min + `output_hash` goal `same` |

Task lẫn loại (vừa chất lượng vừa tốc độ): bắt đầu từ mẫu gần nhất, thêm metric của loại kia vào charter + eval.

## Dự án đã có cách đánh giá riêng

Nhiều dự án đã có test, bộ đáp án, script đo, hoặc nhật ký đánh giá (ví dụ `EVALUATION.md`). Đừng viết lại:
- `rnd.py init <task> --type ... --no-eval` và trỏ `run.command` vào script sẵn có; nếu script đó không ghi đúng
  định dạng metrics, viết một `eval.py` mỏng gọi nó rồi ghi bằng `rnd_eval.Metrics` (bỏ `--no-eval`).
- Kết quả cũ không chạy lại được: ghi tóm tắt vào notebook (`#data`, kèm ngày, commit, con số), không bịa run.
- Nhật ký riêng của dự án vẫn giữ; `run.after` có thể sinh lại phần tóm tắt từ registry. Dù không dùng `rnd/`,
  dự án vẫn làm **Bước 7 Retro** và đưa bài học chung vào playbook.

## Hợp đồng của evaluator

- `rnd.py run` đặt biến môi trường `RND_METRICS_FILE` (ghi vào đâu), `RND_TASK`, `RND_RUN_ID`, `RND_ROOT`, `RND_WORKDIR`.
- Ghi đúng một file: `{"cases": {case: {metric: số}}, "aggregate": {...}, "notes": {...}?, "invalid": "lý do"?}`.
  `notes` (vd. ma trận nhầm lẫn) được lưu trong snapshot run, không được chấm.
- Kiểm tài nguyên **trước** khi đo (`require(paths, modules, commands, min_free_gb)`). Thiếu thì `invalid`, không phải điểm xấu.
- Một case hỏng giữa chừng → cả run `invalid`, không chấm run đo dở.
- Không ghi vào file git-tracked; đo **đúng con số hệ thống dùng để quyết định / in ra cho người dùng** (playbook P8).
- `run.command` dùng `python`; máy chỉ có `python3` thì sửa trong charter của dự án đó.

## Gotchas

- Khi thí nghiệm chạy trong worktree: **code** chỉ sửa trong worktree; ở checkout chính chỉ chạy `rnd.py run/note` và sửa trạng thái giả thuyết trong charter, để registry/notebook giữ cả run bị bác. (Nguồn: fix `rnd-researcher` d2b4eea.)
- Evaluator, fixture và đáp án của dự án để trong repo dự án (`rnd/<task>/`), không để trong `scripts/` của skill — đã từng commit nhầm vào kho skills. (Nguồn: 3c7e60c.)
- Đáp án (`oracle/`) không bao giờ được sinh từ output của chính tool đang chấm, và nằm trong `off_limits`.
- Playbook nằm ở `$ITGVIET_HOME/memory/` (junction `~/.claude/shared-memory`), không phải `docs/memory/`.

## Bước 0 — Đọc trước khi làm

1. `rnd.py playbook`. Áp dụng mục nào liên quan và nói rõ đã áp dụng mục nào.
2. Nếu task đã có: `rnd.py status <task>` và đọc `notebook.md` — **không làm lại giả thuyết đã bị bác** trừ khi có lý do mới.
3. Đọc luật của dự án (AGENTS.md / CLAUDE.md / GEMINI.md) và nhật ký đánh giá sẵn có. Luật dự án thắng skill này.

## Bước 1 — Charter + evaluator (một lần mỗi task)

- `task.question`: câu hỏi trả lời được bằng số đo. "Làm cho tốt hơn" không phải câu hỏi.
- `metrics` (goal `max` / `min` / `same`, tolerance = ngưỡng nhiễu đo được từ một lần chạy lặp, `exact = true` cho số đếm
  và đáp án chính xác) và `constraints` (ngưỡng tuyệt đối, luôn có `why`).
- `report.sections / evidence / audience`; `run.after` (tuỳ chọn) để report luôn có **mọi lần chạy**; `scope` / `off_limits`.
- **Evaluator là việc quan trọng nhất của cả task.** Kiểm tra: case có độc lập không (không so dữ liệu với chính nó)?
  có ground truth không? chưa có thì ghi rõ trong notebook là **baseline tương đối, không phải độ chính xác thật**.
- **Đáp án do hệ thống đóng quyết định** (phần mềm hãng, spec không công khai, chỉ chuyên gia thử được) → loại `oracle`:
  mỗi case là một input mà người dùng / chuyên gia đã thử trên hệ thống thật, ghi `[[oracle]]` ai xác nhận, khi nào,
  bằng cách nào. Muốn tách nguyên nhân thì chuẩn bị **biến thể chỉ đổi một yếu tố** để người có hệ thống thử; mỗi câu
  trả lời thành một case mới (playbook P18). Luật / quy tắc của tool ghi nguồn + mức tin cậy (P19).
- `rnd.py check <task>` bắt charter thiếu câu hỏi, lệnh, metric, nguồn xác nhận, file đáp án, evaluator còn là mẫu,
  hoặc metric không có trong output của run gần nhất.

## Bước 2 — Baseline

`rnd.py run <task> --kind baseline -H "trạng thái hiện tại"` — trên code đã commit nếu có thể (registry ghi `git.dirty`).
Baseline có `baseline_with_failures` nghĩa là trạng thái hiện tại vi phạm constraint: báo người dùng, đó chính là việc cần R&D.
Với metric đo được (không phải số đếm): chạy lại baseline một lần không đổi gì để đo nhiễu, rồi đặt tolerance (P13).

## Bước 3 — Giả thuyết

Thêm vào `[[hypotheses]]` trong charter: một câu, có cơ chế ("vì X nên đổi Y sẽ làm Z tăng"), và case kỳ vọng thay đổi.
Ưu tiên giả thuyết nhắm vào case đang fail. Mỗi thí nghiệm **một thay đổi** để quy được nguyên nhân.

## Bước 4 — Thí nghiệm + cổng

1. Làm trên nhánh `exp/<task>-<slug>` (hoặc worktree riêng), không trên main.
2. Sửa code / tham số trong `scope`.
3. Chạy test của dự án (thay đổi không được làm vỡ test).
4. Từ checkout chính: `rnd.py run <task> -H "<giả thuyết>" --change "<branch>@<sha>" --workdir <worktree>` —
   evaluator chạy trong worktree, registry/notebook **luôn ở checkout chính** để run bị bác vẫn còn lịch sử.
   Dữ liệu lớn bị gitignore (Data/, .venv) thì junction vào worktree; kiểm tra code import từ worktree, không phải từ bản cài editable.
5. Đọc verdict (`invalid` = đo hỏng; run cũ đo hỏng thì `rnd.py invalidate <task> <run-id> --reason ...`. Run invalid không bao giờ thành baseline):
   - `accepted`: constraints giữ, không case nào hồi quy quá tolerance, ≥ 1 cải thiện.
   - `neutral`: không xấu đi, không tốt lên — **không merge** chỉ vì "không hại"; ghi bài học.
   - `rejected`: ghi rõ lý do vào notebook (`#lesson`), cập nhật status giả thuyết.
6. Lặp tối đa số vòng người dùng cho phép (mặc định 3) rồi dừng và report.

**Không bao giờ**: sửa evaluator / đáp án / charter / constraints trong cùng thí nghiệm để làm verdict đẹp hơn
(đổi thước đo là một quyết định riêng, ghi `#decision`, chạy lại baseline); tự merge; tự `promote`.
Sau khi người dùng merge một run `accepted`: `rnd.py promote <task> <run-id>`.

## Bước 5 — Ghi chép

- Registry tự ghi khi `run`. Notebook ghi bằng `rnd.py note <task> "..." --tag lesson|decision|data|bug|idea`.
- Mỗi kết luận trong notebook phải trỏ về run-id làm bằng chứng.
- `rnd.py dashboard` sau mỗi đợt; mở `rnd/dashboard.html` (hoặc publish thành artifact nếu người dùng muốn chia sẻ).

## Bước 6 — Report

Theo `charter.report.sections` (mặc định dùng `templates/report.md`), lưu `rnd/<task>/reports/<YYYY-MM-DD>-<slug>.md`.
Luật chung cho mọi report, bất kể task:
- Câu đầu trả lời câu hỏi của charter, kèm verdict và mức tin cậy.
- Số nào cũng có run-id; so với baseline nào. Đáp án `oracle` ghi ai xác nhận.
- Có mục **"số liệu KHÔNG chứng minh điều gì"**.
- Bằng chứng theo `charter.report.evidence`; thiếu bằng chứng thì không kết luận.

## Bước 7 — Retro (tự cải thiện)

Cuối mỗi đợt (kể cả dự án ghi đánh giá ngoài `rnd/`), trả lời 3 câu và ghi lại:
1. **Bài học riêng task** → notebook `#lesson`.
2. **Bài học dùng được cho dự án khác** → `rnd.py lessons` liệt kê mọi `#lesson`; mục nào dùng được ở dự án khác thì
   thêm/gộp vào playbook (`rnd.py playbook` cho đường dẫn). Tìm mục trùng trước, **gộp thay vì thêm** (giữ ≤ 40 mục),
   mỗi mục có nguồn: dự án, task, run-id, ngày.
3. **Quy trình vướng ở đâu** (bước thừa, thiếu, script thiếu tính năng, mẫu evaluator thiếu) → **đề xuất** diff cho skill
   này cho người dùng duyệt. Không tự sửa SKILL.md / rnd.py khi chưa được đồng ý. Khi đồng ý: sửa trong
   `$ITGVIET_HOME/skills/rnd-loop`, tăng `metadata.version`, commit vào repo skills, cập nhật bản chép
   `rnd/_lib` của dự án bằng `--refresh-lib` khi cần.

## Khi người dùng chỉ hỏi "đã đủ tốt chưa?"

Chạy (hoặc đọc) baseline, đối chiếu constraints, trả lời GO / NO-GO / GO có điều kiện kèm điều kiện đo được.
Nếu chưa có charter: đề xuất charter trước, vì không có thước đo thì không có câu trả lời.
