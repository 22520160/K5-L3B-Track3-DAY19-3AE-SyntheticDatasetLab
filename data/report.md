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

### Chấm lại toàn bộ: `v1` → `v2` (160 lượt chung)

PASS: 128 → 128. PASS→FAIL: 0, FAIL→PASS: 0.

### Chấm tay

Rút ngẫu nhiên (`review_sample.py`, seed 0), người chấm không thấy kết quả verifier: verifier đồng ý với người 30/30 = 100.0%.


