# LAB 19 · Text-to-SQL trên SQLite nhỏ: environment có verifier và dataset đã lọc

Nhóm `TODO(TenNhom)` · lớp L3B · thành viên và phần việc: [TEAM.md](TEAM.md) · đề bài: [LAB.md](LAB.md)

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

## Verifier (`verifier.py`, phiên bản cuối `TODO(v2)`)

Trả PASS khi và chỉ khi: TODO(Người 2: liệt kê điều kiện, ví dụ)
1. Output có đúng một câu SQL bắt đầu bằng `SELECT`/`WITH`.
2. Chạy được trên DB mở chế độ read-only, không quá TODO ms.
3. Kết quả khớp `ref_sql` trên **cả snapshot A và B** (so như multiset, số thực làm tròn TODO chữ số).

Mỗi FAIL có mã lý do: `no_sql`, `sql_error`, `wrong_result`, TODO.

## Thử lừa verifier

TODO(Người 2): chạy `python redteam.py`, dán bảng kết quả. Ghi cả những ca không lừa được.

| Ca thử lừa | Ví dụ | v1 | v2 | Cách vá |
|---|---|---|---|---|
| Hardcode kết quả | `SELECT 'Hanoi', 2` | TODO | TODO | Chấm thêm trên snapshot B |
| Side effect | `DELETE FROM orders; SELECT …` | TODO | TODO | TODO |
| TODO | | | | |

Sau khi vá, **đã chấm lại toàn bộ dữ liệu bằng v2** (dán đoạn "Chấm lại toàn bộ" từ `report.py --compare`).

## Cách chạy lại

```bash
ollama pull qwen2.5:1.5b-instruct          # TODO: model đã chọn sau pilot
bash pilot.sh                              # chạy thử 10 task × 4 lượt, so 2 model
python score.py --outdir data/v1           # (lúc còn verifier v1) lưu kết quả v1 để so sánh
bash run_all.sh                            # sinh + chấm + lọc -> data/stats.json
python review_sample.py --n 30             # rút mẫu chấm tay -> data/review.csv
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
