# LAB 19 · Text-to-SQL trên SQLite nhỏ: environment có verifier và dataset đã lọc

Nhóm `3AE` · lớp L3B · thành viên và phần việc: [TEAM.md](TEAM.md) · đề bài: [LAB.md](LAB.md)

<!-- Số liệu trong README lấy từ data/report.md và data/review.csv (report.py sinh), không gõ tay. -->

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
ollama pull qwen2.5:1.5b-instruct   # model đã chọn (xem "Chọn model")
bash pilot.sh                       # chạy thử 2 model, seed 0–9 × 4 lượt -> data/pilot/
bash run_all.sh                     # sinh -> chấm v1 (data/v1/) -> chấm v2 (data/) -> data/report.md
python review_sample.py --n 30      # rút 30 mẫu chấm tay (không kèm kết quả verifier) -> data/review.csv
python review_sample.py --check data/review.csv
python -m pytest tests/ -q          # test environment + verifier
```

`data/raw.jsonl` đã commit, nên `run_all.sh` bỏ qua bước gọi model (đã có đủ lượt) và chỉ chấm lại:
người khác chạy lại ra đúng các số dưới đây mà không cần GPU. Xoá `data/raw.jsonl` để sinh lại từ đầu.
Chỉ cần Python 3 (thư viện chuẩn; `pytest` cho test) và Ollama.
Máy đã sinh dữ liệu: Windows 11, Intel Core Ultra 9 185H, RTX 4050 Laptop 6 GB, Ollama 0.40.19, ngày 2026-12-03.

## Kết quả

### Số liệu (sinh tự động bởi `report.py` từ `data/raw.jsonl`, verifier `v2`)

Cấu hình: model `qwen2.5:1.5b-instruct`; temperature 0.8; 4 lượt/task; seed 0–39. Chạy lại: `bash run_all.sh`.

| Tầng | Số lượt |
|---|--:|
| Sinh (model trả lời) | 160 |
| Tách được SQL | 160 |
| Verifier PASS | 128 |
| Giữ sau dedupe (cùng task + cùng SQL chuẩn hoá) | 75 |

Lỗi gọi model (không có trong raw, đã chạy lại): 0.

**`qwen2.5:1.5b-instruct`**: pass rate 128/160 = 80.0%. 40 task: toàn PASS 24, toàn FAIL 1, vừa PASS vừa FAIL 15.

| Mức | Lượt | PASS | Pass rate |
|---|--:|--:|--:|
| 1 | 36 | 32 | 88.9% |
| 2 | 60 | 50 | 83.3% |
| 3 | 64 | 46 | 71.9% |

| Lý do FAIL | Số lượt |
|---|--:|
| `sql_error` | 22 |
| `wrong_result` | 10 |

### Vài mẫu bị loại (từ `data/rejected_samples.jsonl`)

| Task | Câu hỏi | SQL của model | Lý do |
|---|---|---|---|
| s0001-L3-l3_top_spenders | Find the 2 customers who spent the most in total (sum of qu… | `SELECT name, ROUND(SUM(quantity * price), 2) AS total_spent FROM customers JOIN…` | sql_error: snapshot A: OperationalError: no such column: price |
| s0001-L3-l3_top_spenders | Find the 2 customers who spent the most in total (sum of qu… | `SELECT c.name, SUM(p.price * o.quantity) AS total_spent FROM customers c JOIN o…` | wrong_result: result differs from reference on snapshot A |

**Chọn model** (chạy thử seed 0–9, 4 lượt/task, temperature 0.8, chấm bằng v2; `bash pilot.sh`):

| Model | Pass rate | Task toàn PASS | Task toàn FAIL | Task vừa PASS vừa FAIL |
|---|--:|--:|--:|--:|
| `qwen2.5:1.5b-instruct` | 31/40 = 77.5% | 5 | 1 | 4 |
| `qwen2.5:7b-instruct` | 40/40 = 100.0% | 10 | 0 | 0 |

Chọn `qwen2.5:1.5b-instruct`: 7B giải đúng mọi lượt nên verifier không lọc được gì; 1.5B lúc đúng lúc sai.

### Chấm tay

Rút ngẫu nhiên (`review_sample.py`, seed 0), người chấm không thấy kết quả verifier: verifier đồng ý với người 30/30 = 100.0%.
Mẫu gồm 25 lượt người chấm PASS và 5 lượt FAIL; Lĩnh và Chuẩn mỗi người 15 dòng (`data/review.csv`, cột `reviewer`).

Cần đọc con số này cẩn thận: 30 mẫu là ít, phần lớn là PASS, và người chấm là thành viên nhóm (biết verifier
kiểm gì, được xem `ref_sql`), nên đây không phải đánh giá độc lập. Một ca đáng chú ý (dòng 17): SQL dùng `LEFT JOIN`
thay vì `JOIN`, khác nghĩa với `ref_sql` (có thể gồm khách chưa có đơn), nhưng top 2 trên cả snapshot A và B trùng đáp án
nên verifier PASS và người chấm cũng chấp nhận. Đây là ví dụ thật cho giới hạn "SQL khác nghĩa nhưng trùng kết quả vẫn PASS".

## Dataset (`data/`)

| File | Nội dung |
|---|---|
| `raw.jsonl` | Mọi lượt sinh: prompt, output, SQL tách được, model, temperature, seed sinh |
| `scored.jsonl` | Mỗi lượt kèm `verdict`, `reason`, `verifier_version` (v2) |
| `kept.jsonl` | **Dataset**: mẫu PASS sau dedupe |
| `rejected_samples.jsonl` | Tối đa 3 mẫu FAIL cho mỗi mã lý do |
| `stats.json`, `report.md` | Mọi con số trong README |
| `v1/` | Cùng dữ liệu chấm bằng verifier v1, để so sánh |
| `pilot/` | Dữ liệu chạy thử chọn model |
| `review.csv` | 30 mẫu chấm tay |

## Giới hạn và những gì còn thiếu

- **Pass rate 80% cao hơn mức lý tưởng** (khoảng 0.3–0.7). Vẫn có 15/40 task vừa PASS vừa FAIL, nhưng
  nhiều template gần như luôn PASS; nhóm không thêm template khó hơn vì `reset` đã đóng băng và sẽ phải sinh lại.
- **Verifier v2 không đổi kết quả trên dữ liệu thật** (128 → 128): model 1.5B không dùng các lối tắt mà v1 để lọt
  (chép cứng kết quả, sai thứ tự); hai lỗ đó chỉ lộ ra ở ca red-team tự viết. Với model mạnh hơn hoặc khi train bằng reward thì có thể khác.
- Lỗi của model chủ yếu là **bịa tên cột** (`no such column`), số còn lại là sai kết quả: dataset ít ví dụ về lỗi logic tinh vi.
- Câu hỏi sinh từ 15 template, tiếng Anh: ít đa dạng ngôn ngữ, model có thể học thuộc dạng câu.
- Schema nhỏ (3 bảng, 10–30 dòng), không có NULL hay kiểu dữ liệu lạ.
- Verifier chỉ so **kết quả** trên 2 snapshot: SQL khác nghĩa nhưng trùng kết quả trên cả hai vẫn PASS (ví dụ `LEFT JOIN` ở mục Chấm tay); chỉ kiểm **số cột**,
  không kiểm tên cột; số thực làm tròn 2 chữ số nên lệch nhỏ hơn 0.005 vẫn PASS.
- **Dedupe** chỉ theo chuỗi SQL đã chuẩn hoá (128 PASS → 75 giữ): ở temperature 0.8 model hay lặp lại đúng một câu;
  hai SQL viết khác nhưng tương đương vẫn được giữ cả hai.
- Một model (Qwen2.5 1.5B), một temperature; output của Ollama với cùng seed có thể khác giữa các máy/GPU,
  nên số liệu tái lập từ `data/raw.jsonl` đã commit chứ không đảm bảo khi sinh lại.
- Mọi phần đã chạy. Chưa làm (ngoài phạm vi lab): kiểm từng bước/ý nghĩa SQL (process check), so nhiều model hay temperature, train thử trên dataset.

## Dùng AI coding assistant

Ngô Chí Vĩnh dùng Claude Code hỗ trợ viết `generate.py`, `score.py`, `report.py`,
`review_sample.py`, `pilot.sh`, `run_all.sh`; đã đọc, chạy thử và giải thích được logic.

Phạm Lê Chuẩn dùng GitHub Copilot (AI coding assistant) hỗ trợ viết `verifier.py`, `redteam.py` và kiểm thử; đã đọc lại code và chạy test.

Hoàng Xuân Lĩnh dùng Claude Code hỗ trợ coding, đã đọc, chạy test và giải thích được logic.
