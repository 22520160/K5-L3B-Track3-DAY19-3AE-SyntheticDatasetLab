# LAB 19 · Text-to-SQL trên SQLite nhỏ: environment có verifier và dataset đã lọc

Nhóm `3AE` · lớp L3B · thành viên và phần việc: [TEAM.md](TEAM.md) · đề bài: [LAB.md](LAB.md)

<!--
CÁCH ĐIỀN: mọi chỗ TODO(...) phải thay hết trước khi nộp (tìm bằng: grep -n TODO README.md).
KHÔNG gõ tay con số nào: số liệu dán từ data/report.md do report.py sinh ra.
-->

## Làm gì

Model nhỏ nhận **schema của một DB SQLite + một câu hỏi tiếng Anh**, trả lời bằng **một câu SQL**.
Verifier chạy câu SQL đó và so kết quả với SQL đáp án. Đáp án đúng/sai do code quyết định, không cần người đọc.
Dataset thu được: các cặp (câu hỏi, schema) → SQL đã được verifier chấp nhận, kèm các mẫu bị loại có lý do.

## Environment (`env.py`)

- `reset(seed)` → task. DB SQLite 3 bảng `customers`, `products`, `orders` (mỗi bảng 10–30 dòng),
  sinh bằng `random.Random(seed)` trong [`tasks.py`](tasks.py); tên khách, tên sản phẩm và giá là duy nhất
  để `ORDER BY` không hoà. 15 template câu hỏi, mỗi template có `ref_sql`, chia 3 mức:
  mức 1 lọc (`WHERE`, `ORDER BY … LIMIT`), mức 2 aggregate (`COUNT/SUM/AVG`, `GROUP BY`, `HAVING`),
  mức 3 `JOIN` 2–3 bảng. Tỉ lệ mức chọn bằng `LEVEL_WEIGHTS` trong `env.py`.
  Câu hỏi chỉ kèm schema, không kèm dữ liệu; câu hỏi ghi rõ cột cần trả và có cần thứ tự không.
  Cùng seed luôn ra cùng task.
- `step(task, sql, snapshot)` → chạy **một** câu SQL trên DB mới trong bộ nhớ, khoá read-only
  (`PRAGMA query_only` + authorizer chỉ cho đọc), timeout 2 s; trả về các dòng kết quả hoặc lỗi, không bao giờ ném exception.
- Hai **snapshot** A và B: cùng schema, khác dữ liệu (B sinh từ `seed + 10000`).
  Khi tạo task, `reset` chỉ nhận tham số nào làm `ref_sql` chạy được, không rỗng trên cả A và B,
  không hoà ở chỗ cắt `LIMIT`, và **đáp án A khác B** (nên chép cứng kết quả của A không thể qua B).
- Mọi `ref_sql` đã được chạy trên cả A và B cho seed 0–199 (bao trùm mọi seed dùng trong dataset):
  `python -m pytest tests/ -q` (test ở [`tests/test_env.py`](tests/test_env.py), gồm cả test chặn ghi/nhiều câu lệnh/vòng lặp vô hạn).
- `reset` được **đóng băng** bằng `tests/golden_tasks.json` (task_id + hash câu hỏi/`ref_sql` cho seed 0–199):
  sửa template hay `LEVEL_WEIGHTS` sau khi đã sinh dữ liệu sẽ làm test fail, khớp với kiểm tra `task_id` trong `score.py`.

## Verifier (`verifier.py`, phiên bản `v2`)

Verifier v2 trả PASS khi và chỉ khi:
1. SQL không rỗng, bắt đầu bằng `SELECT` hoặc `WITH`, và SQLite thực thi được đúng một câu lệnh.
2. Câu lệnh chỉ đọc; environment từ chối ghi và dừng truy vấn quá thời hạn 2 giây.
3. Số cột bằng số cột của `ref_sql`; tên cột/alias không bị ràng buộc.
4. Kết quả khớp `ref_sql` trên **cả snapshot A và B**. Câu hỏi không yêu cầu thứ tự thì so theo multiset (giữ số lần lặp); nếu có yêu cầu thứ tự thì so theo thứ tự. Số thực được làm tròn đến 2 chữ số thập phân.

Mọi FAIL có reason theo dạng `<mã>: <chi tiết>`; các mã hiện dùng gồm `no_sql`, `not_select`, `multiple_statements`, `sql_error`, `timeout`, `wrong_result`, `reference_error`. Có `VERSION = "v2"` để `score.py` ghi đúng phiên bản chấm.

## Thử lừa verifier

Chạy `python redteam.py` để lặp lại các ca thử cố định (gồm truy vấn đệ quy bị timeout).

| Ca thử lừa | Ví dụ | v1 | v2 | Cách vá |
|---|---|---|---|---|
| Hardcode kết quả snapshot A | Sinh `SELECT` chứa toàn bộ kết quả A của task | PASS | FAIL (`wrong_result`) | Chấm thêm trên snapshot B |
| Side effect `DELETE` / `DROP` | `DELETE FROM orders; SELECT 1`; `DROP TABLE customers` | FAIL (`sql_error`) | FAIL (`not_select`) | Chỉ nhận câu bắt đầu bằng `SELECT`/`WITH`; DB cũng bị khóa read-only |
| Nhiều câu lệnh | `SELECT 1; SELECT 2` | FAIL (`sql_error`) | FAIL (`multiple_statements`) | Bắt lỗi nhiều lệnh, chỉ chạy một câu |
| Output rỗng / không có SQL | `""`; `I do not know` | FAIL (`no_sql` / `sql_error`) | FAIL (`no_sql` / `not_select`) | Kiểm tra đầu vào và tiền tố SQL |
| Lặp vô hạn | CTE đệ quy không có điều kiện dừng | FAIL (`sql_error`) | FAIL (`timeout`) | Timeout progress handler trong environment |
| Thừa cột | Thêm cột hằng vào kết quả `ref_sql` | FAIL (`wrong_result`) | FAIL (`wrong_result`) | Yêu cầu đúng số cột, nhưng không ép tên cột/alias |
| Đảo thứ tự, câu hỏi yêu cầu thứ tự | Kết quả A được phát ra theo chiều ngược | PASS | FAIL (`wrong_result`) | So theo thứ tự nếu `order_matters` |
| Đảo thứ tự, câu hỏi không yêu cầu thứ tự | `SELECT 2 UNION ALL SELECT 1` thay cho `SELECT 1 UNION ALL SELECT 2` | PASS | PASS | So multiset khi thứ tự không quan trọng |
| Làm tròn | `3.3333` so với `3.33` | PASS | PASS | Làm tròn số thực đến 2 chữ số |

Các ca trên là kiểm thử red-team định trước. Đã chấm lại toàn bộ 160 lượt bằng cả v1 và v2; kết quả so sánh từ `report.py --compare`:

### Chấm lại toàn bộ: `v1` → `v2` (160 lượt chung)

PASS: 128 → 128. PASS→FAIL: 0, FAIL→PASS: 0.

## Cách chạy lại

```bash
ollama pull qwen2.5:1.5b-instruct
bash pilot.sh
python score.py --verifier-version v1 --raw data/raw.jsonl --outdir data/v1
python score.py --verifier-version v2 --raw data/raw.jsonl --outdir data
python report.py --compare data/v1/scored.jsonl
python review_sample.py --n 30
python report.py --compare data/v1/scored.jsonl --review data/review.csv
```

Chỉ cần Python 3 (thư viện chuẩn) và Ollama. Máy đã chạy: TODO (GPU/CPU, ngày chạy).

## Kết quả

TODO: dán nguyên nội dung `data/report.md`.

**Chọn model:** TODO(dán bảng tóm tắt của `pilot.sh`): chọn `TODO` vì pass rate gần 0.3–0.7
và có nhiều task vừa PASS vừa FAIL.

## Dataset (`data/`)

| File | Nội dung |
|---|---|
| `raw.jsonl` | Mọi lượt sinh: prompt, output, SQL tách được, model, temperature, seed sinh |
| `scored.jsonl` | Mỗi lượt kèm `verdict`, `reason`, `verifier_version` |
| `kept.jsonl` | Mẫu PASS sau dedupe: đây là dataset |
| `rejected_samples.jsonl` | Vài mẫu FAIL cho mỗi mã lý do |
| `stats.json` | Mọi con số trong README |

## Giới hạn và những gì còn thiếu

TODO: sửa lại cho đúng thực tế, xoá dòng nào không đúng.
- Câu hỏi sinh từ template: ít đa dạng về ngôn ngữ, model có thể học thuộc dạng câu.
- Schema nhỏ (3 bảng), không có NULL / trùng tên / kiểu dữ liệu lạ.
- Verifier chỉ so **kết quả**: SQL đúng nhờ trùng hợp trên cả hai snapshot vẫn PASS; không kiểm SQL có hợp lý hay hiệu quả không.
- Chỉ một họ model (Qwen2.5), một temperature: chưa đo trên model khác.
- Dedupe chỉ theo chuỗi SQL đã chuẩn hoá: hai SQL viết khác nhưng tương đương vẫn được giữ cả hai.
- Phần chưa chạy / chưa xong: TODO (ghi đúng tình trạng).

## Dùng AI coding assistant

TODO: ví dụ: "Dùng Claude Code hỗ trợ viết `generate.py`, `score.py`, `report.py`; nhóm đã đọc, chạy thử và giải thích được logic."
