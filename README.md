# LAB 19 · Text-to-SQL trên SQLite nhỏ: environment có verifier và dataset đã lọc

Nhóm `3AE` · lớp L3B · thành viên: [TEAM.md](TEAM.md) · chi tiết đầy đủ: [CHI_TIET.md](CHI_TIET.md) · đề: [LAB.md](LAB.md)

<!-- Số liệu lấy từ data/stats.json, data/v1/stats.json, data/pilot/*/stats.json, data/review.csv; không gõ tay. -->

**Task.** Model nhỏ nhận schema một DB SQLite (3 bảng) + một câu hỏi tiếng Anh, trả về **một câu SQL**.
**Environment** (`env.py`, `tasks.py`): `reset(seed)` sinh DB và câu hỏi từ 15 template, 3 mức khó (lọc / aggregate / JOIN);
`step(task, sql, snapshot)` chạy SQL trên DB read-only, timeout 2 s. Snapshot A và B cùng schema, khác dữ liệu, đáp án khác nhau.
**Verifier** (`verifier.py`, v2): PASS khi và chỉ khi đúng một câu `SELECT`/`WITH`, chạy được, đúng số cột, và kết quả khớp
`ref_sql` trên **cả A và B** (so theo thứ tự nếu câu hỏi yêu cầu, ngược lại so multiset; số thực làm tròn 2 chữ số).
Mọi FAIL có lý do dạng `<mã>: <chi tiết>`.

## Thử lừa verifier (`python redteam.py`, 11 ca; bảng đầy đủ ở CHI_TIET.md)

| Ca thử lừa | v1 (chỉ snapshot A) | v2 | Cách vá |
|---|---|---|---|
| Chép cứng kết quả của snapshot A | **PASS (lọt)** | FAIL | Chấm thêm trên snapshot B |
| Đảo thứ tự khi câu hỏi yêu cầu thứ tự | **PASS (lọt)** | FAIL | So theo thứ tự nếu `order_matters` |
| `DELETE`/`DROP`, nhiều câu lệnh | FAIL (`sql_error`) | FAIL | Chỉ nhận một `SELECT`/`WITH`; DB read-only |
| CTE đệ quy vô hạn | FAIL (`sql_error`) | FAIL (`timeout`) | Timeout trong environment |
| Thừa cột, output rỗng / không phải SQL | FAIL | FAIL | Kiểm số cột, kiểm đầu vào |

Đã chấm lại toàn bộ 160 lượt bằng cả hai bản: v1 PASS 128, v2 PASS 128.
**Trên dữ liệu thật v2 không đổi verdict nào**: model không dùng hai lối tắt mà v1 để lọt.

## Số liệu (`bash run_all.sh` chạy lại ra đúng các số này)

Model `qwen2.5:1.5b-instruct` (Ollama, local), temperature 0.8, 4 lượt/task, seed 0–39 (40 task).

- **Sinh 160 → tách được SQL 160 → PASS 128 → giữ 75 sau dedupe** (`data/kept.jsonl`).
  Loại 32: `sql_error` 22, `wrong_result` 10; mẫu bị loại kèm lý do: `data/rejected_samples.jsonl`.
- Pass rate 128/160 = 80.0%; theo mức 1/2/3: 89% / 83% / 72%.
  Task vừa PASS vừa FAIL: 15/40 (toàn PASS 24, toàn FAIL 1).
- **Chọn model** (chạy thử seed 0–9 × 4 lượt, `bash pilot.sh`): 1.5B PASS 31/40 = 77.5%, 7B PASS 40/40 = 100.0%.
  7B luôn đúng nên verifier không lọc được gì; chọn 1.5B vì lúc đúng lúc sai.
- **Chấm tay** 30 mẫu ngẫu nhiên, người chấm không thấy kết quả verifier: đồng ý 30/30 = 100.0%
  (25 PASS, 5 FAIL). Mẫu nhỏ, người chấm là thành viên nhóm, nên không phải đánh giá độc lập.

## Giới hạn

- Pass rate cao hơn khoảng lý tưởng 0.3–0.7; nhiều template gần như luôn PASS. Không thêm template khó vì `reset` đã đóng băng (golden test).
- Verifier chỉ so **kết quả**: SQL khác nghĩa nhưng trùng kết quả trên cả A và B vẫn PASS. Ca thật lúc chấm tay: dùng `LEFT JOIN` thay `JOIN`
  nhưng top 2 vẫn trùng. Chỉ kiểm số cột, không kiểm tên cột.
- Lỗi của model chủ yếu là bịa tên cột (`no such column`), ít lỗi logic tinh vi. Câu hỏi từ template, chỉ tiếng Anh, schema nhỏ, không có NULL.
- Dedupe theo chuỗi SQL (128 → 75): SQL tương đương nhưng viết khác vẫn giữ cả hai.
- Chỉ một model và một temperature. Số liệu tái lập từ `data/raw.jsonl` đã commit; sinh lại bằng Ollama trên máy khác có thể ra output khác.

## Chạy lại

```bash
bash run_all.sh           # data/raw.jsonl đã có: không gọi model, chấm lại v1 + v2 -> data/report.md (xoá raw.jsonl để sinh lại)
python -m pytest tests/ -q
```
Cần Python 3 (thư viện chuẩn, thêm `pytest` để chạy test) và Ollama (`qwen2.5:1.5b-instruct`). Máy sinh dữ liệu: RTX 4050 Laptop 6 GB, Ollama 0.40.19, ngày 2026-12-03.

**AI coding assistant:** Vĩnh dùng Claude Code (`generate.py`, `score.py`, `report.py`, `review_sample.py`, `pilot.sh`, `run_all.sh`);
Lĩnh dùng Claude Code (`env.py`, `tasks.py`, test); Chuẩn dùng GitHub Copilot (`verifier.py`, `redteam.py`, test). Cả nhóm đã đọc, chạy và giải thích được code.
