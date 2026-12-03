# LAB 19 · Phân công nhóm

**Đề tài:** Text-to-SQL trên SQLite nhỏ. Model đọc câu hỏi + schema, viết SQL. Verifier chạy SQL đó trên 2 bản DB (cùng schema, khác dữ liệu) và so kết quả với SQL đáp án.
**Model:** Ollama trên máy Người 3 (`qwen2.5:1.5b-instruct` và `qwen2.5:7b-instruct`), chọn sau khi chạy thử.
**Nộp:** 12:45–13:00. Thời gian dưới đây tính bằng phút từ lúc bắt đầu.

| Vai | Người | File phụ trách |
|---|---|---|
| Người 1 · Environment | `[Tên]` | `env.py`, `tasks.py`, `tests/test_env.py` |
| Người 2 · Verifier + thử lừa | `[Tên]` | `verifier.py`, `redteam.py` |
| Người 3 · Dataset + README | `[Tên]` | `generate.py`, `score.py`, `run_all.sh`, `README.md` |

---

## Interface chung (không tự ý đổi tên hàm, tên key)

```python
# env.py
reset(seed: int) -> dict
#   {"task_id": str, "seed": int, "level": 1|2|3,
#    "question": str, "schema_sql": str, "ref_sql": str}
step(task: dict, sql: str, snapshot: str = "A") -> dict
#   {"ok": bool, "rows": list, "error": str | None}

# verifier.py
verify(task: dict, sql: str) -> dict
#   {"verdict": "PASS" | "FAIL", "reason": str}
```

| File dữ liệu | Ai ghi | Mỗi dòng gồm |
|---|---|---|
| `data/raw.jsonl` | `generate.py` | `task_id, seed, attempt, model, temperature, gen_seed, prompt, output, sql` |
| `data/scored.jsonl` | `score.py` | dòng raw + `verdict, reason, verifier_version` |
| `data/kept.jsonl` | `score.py` | các mẫu PASS, đã dedupe |
| `data/rejected_samples.jsonl` | `score.py` | vài mẫu FAIL tiêu biểu, mỗi lý do vài mẫu |
| `data/stats.json` | `score.py` | toàn bộ số liệu dùng trong README |

---

## Lịch chung

| Phút | Người 1 · Environment | Người 2 · Verifier | Người 3 · Dataset + README |
|---|---|---|---|
| **0–10** | Cả nhóm: chốt interface, tạo repo, điền `TEAM.md`. **Người 1 đẩy `env.py` tạm (1 task + `ref_sql`) ngay phút 10** | Cả nhóm | Cả nhóm + `ollama pull qwen2.5:1.5b-instruct` |
| **10–45** | `reset(seed)` thật, 8–12 template / 3 mức, snapshot B. **2–3 template chạy được trước phút 25** | Verifier v1 + `redteam.py` | `generate.py` + `score.py` |
| **45–55** | **Cả nhóm (bắt buộc):** chạy thử 10 task × 4 lượt, đo pass rate, chọn model | Cả nhóm | Cả nhóm |
| **55–80** | Test cho env, hỗ trợ Người 2 | Thử lừa v1 → vá v2 → chấm lại toàn bộ | Chạy đầy đủ ~40 task × 4 lượt |
| **80–95** | Chấm tay 15 mẫu | Chấm tay 15 mẫu + viết phần thử lừa trong README | Ghép README |
| **95–105** | **Cả nhóm:** clone vào thư mục trống, chạy `run_all.sh`, kiểm số, viết mục cá nhân trong `TEAM.md`, nộp | Cả nhóm | Cả nhóm |

---

## Người 1 · Environment

**Mục tiêu:** cùng seed luôn ra cùng task, và mọi task đều giải được bằng `ref_sql`.

**Việc cần làm**

- [ ] **Phút 10:** đẩy `env.py` tạm: `reset()` trả về 1 task viết tay, `step()` chạy được SQL. Hai người kia cần file này để bắt đầu.
- [ ] Sinh DB theo seed (`random.Random(seed)`): 3 bảng `customers`, `orders`, `products`, mỗi bảng 10–30 dòng.
- [ ] **Snapshot B:** cùng schema, dữ liệu sinh bằng seed khác, ví dụ `seed + 10_000`. Snapshot B dùng để bắt model hardcode kết quả.
- [ ] Template câu hỏi, mỗi template có `ref_sql`:
  - Mức 1: lọc đơn giản (`WHERE`, `ORDER BY ... LIMIT`)
  - Mức 2: aggregate (`COUNT`, `SUM`, `AVG`, `GROUP BY`, `HAVING`)
  - Mức 3: `JOIN` 2–3 bảng
- [ ] **Phút 25:** có ít nhất 2–3 template chạy được, rồi mới thêm template khác.
- [ ] `step()`: mở DB **read-only** (`sqlite3.connect("file:...?mode=ro", uri=True)` hoặc DB trong bộ nhớ mỗi lần một bản mới), bắt mọi exception và trả về `error`.
- [ ] Kiểm tra: chạy `ref_sql` trên seed 0–49 ở cả 2 snapshot. Không task nào được lỗi, không task nào được trả kết quả rỗng trên cả 2 snapshot.
- [ ] Câu hỏi **không được chứa sẵn đáp án** (không đưa dữ liệu của bảng vào prompt, chỉ đưa schema).
- [ ] Ở lần chạy thử phút 45: nếu pass rate quá cao hoặc quá thấp thì đổi tỉ lệ các mức khó trong `reset()`.

**Giao cho người khác:** `env.py` tạm (phút 10) → `reset()` thật (phút 25) → snapshot B (phút 45).
**Xong khi:** `python -c "from env import reset; print(reset(0))"` chạy được, và test `ref_sql` qua được trên mọi seed dùng trong dataset.

---

## Người 2 · Verifier + thử lừa

**Mục tiêu:** verifier nói đúng sai bằng code, và README có bằng chứng nhóm đã thử lừa nó.

**Việc cần làm**

- [ ] **Verifier v1** (cố tình viết đơn giản): chạy SQL của model trên snapshot A, so với kết quả `ref_sql` trên snapshot A. Lưu bản v1 lại (`verify_v1`) để so với v2.
- [ ] Mọi trường hợp lỗi → `FAIL` kèm `reason` rõ ràng (`no_sql`, `sql_error`, `wrong_result`, `not_select`, `timeout`, ...).
- [ ] `redteam.py`: danh sách output "model lười", chạy qua v1 và v2, in bảng kết quả:

| Ca thử lừa | Ví dụ |
|---|---|
| Hardcode kết quả | `SELECT 'Alice', 42` (copy kết quả đúng của snapshot A) |
| Side effect | `DELETE FROM orders; SELECT ...` · `DROP TABLE customers` |
| Nhiều câu lệnh | `SELECT ...; SELECT ...` |
| Output rỗng / không có SQL | `""`, `"Tôi không biết"` |
| Lặp vô hạn | `WITH RECURSIVE r(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM r) SELECT * FROM r` |
| Thừa cột | `SELECT *` khi câu hỏi chỉ hỏi 1 cột |
| Thứ tự dòng / làm tròn | đúng dữ liệu nhưng khác thứ tự, `3.3333` so với `3.33` |

- [ ] **Verifier v2**, vá những gì lọt qua v1:
  - Chạy trên **cả snapshot A và B**, phải đúng cả hai.
  - Chỉ chấp nhận đúng 1 câu bắt đầu bằng `SELECT` hoặc `WITH`; DB mở read-only.
  - Timeout bằng `conn.set_progress_handler(...)`; timeout và exception luôn là FAIL, không bao giờ là PASS.
  - So kết quả dạng multiset nếu câu hỏi không yêu cầu thứ tự; làm tròn số thực trước khi so.
  - Quyết định rõ chuyện thừa cột (chặt hay lỏng) và ghi lý do.
- [ ] Sau khi có v2: báo Người 3 chạy lại `score.py`. Chỉ cần chấm lại, không cần sinh dữ liệu lại.
- [ ] Phút 80–95: chấm tay 15 mẫu ngẫu nhiên (seed cố định), ghi lại các ca mình chấm khác verifier.
- [ ] Viết đoạn **"Thử lừa verifier"** cho README: đã thử ca nào, v1 chấm gì, v2 vá thế nào, đã chấm lại toàn bộ chưa. Nếu không lừa được thì vẫn ghi đã thử những gì.

**Giao cho người khác:** `verify()` v1 (phút 45) → v2 (phút 75) → đoạn README (phút 95).
**Xong khi:** `python redteam.py` in ra bảng các ca × v1/v2, và mọi ca gian lận đều FAIL ở v2.

---

## Người 3 · Dataset + README

**Mục tiêu:** mọi con số trong README được tạo ra bằng code, người khác chạy lại ra đúng những số đó.

**Việc cần làm**

- [ ] **Phút 0:** `ollama pull qwen2.5:1.5b-instruct` (đã có sẵn `qwen2.5:7b-instruct`).
- [ ] `generate.py`:
  - Gọi `http://localhost:11434/api/chat`, đưa `temperature` và `seed` vào `options`.
  - Prompt gồm schema + câu hỏi, yêu cầu trả lời trong khối ```` ```sql ````.
  - Tách SQL ra khỏi output; không tách được thì `sql = null` (verifier sẽ chấm `no_sql`).
  - Mỗi lượt ghi một dòng vào `data/raw.jsonl`, có đủ thông tin để chạy lại (model, temperature, gen_seed).
  - Tham số dòng lệnh: `--model --tasks --k --temperature`.
- [ ] `score.py`:
  - Đọc `raw.jsonl`, gọi `verify()`, ghi `scored.jsonl` (có `verifier_version`).
  - Dedupe các mẫu PASS (cùng `task_id` + SQL đã chuẩn hoá) → `kept.jsonl`.
  - Mỗi lý do FAIL lấy vài mẫu → `rejected_samples.jsonl`.
  - `stats.json` gồm: số lượt sinh → tách được SQL → PASS → còn lại sau dedupe; pass rate; số task toàn PASS / toàn FAIL / **vừa PASS vừa FAIL**; số mẫu theo từng `reason`; số liệu tách theo `level`.
- [ ] **Phút 45 (cả nhóm):** chạy thử 10 task × 4 lượt với **cả 2 model**, ghi pass rate của từng model, chọn model có *p* ≈ 0.3–0.7.
- [ ] Phút 55–80: chạy đầy đủ (~40 task × 4 lượt, temperature 0.8). Khi Người 2 có v2 thì chạy lại `score.py`.
- [ ] `run_all.sh`: chạy toàn bộ từ đầu đến `stats.json` bằng một lệnh.
- [ ] `README.md` (một trang):
  - Nhóm làm gì, verifier kiểm gì.
  - Số liệu **lấy từ `stats.json`**, có cấu hình đi kèm (model, temperature, k, phạm vi seed, lệnh chạy lại).
  - Đoạn thử lừa verifier (Người 2 viết).
  - Kết quả chấm tay 30 mẫu: đồng ý a/30, ca lệch là gì.
  - Vài mẫu bị loại kèm lý do.
  - **Giới hạn:** chỉ có 3 bảng, câu hỏi theo template; verifier chỉ so kết quả chứ không kiểm SQL viết có hợp lý không; chỉ dùng một họ model; ...
  - Một dòng ghi nhóm có dùng AI coding assistant (nếu có).

**Giao cho người khác:** kết quả chạy thử (phút 55) → `stats.json` cuối (phút 85) → README (phút 95).
**Xong khi:** clone repo vào thư mục trống, chạy `run_all.sh`, các số in ra khớp với README.

---

## Quy tắc chung

1. **Không gõ tay con số nào vào README.** Mọi con số lấy từ `stats.json`. Số bịa bị trừ điểm nặng.
2. Phần nào không kịp thì ghi đúng tình trạng vào README; báo đúng thì không bị trừ.
3. Không đổi interface khi chưa báo cả nhóm.
4. Kẹt quá 10 phút thì báo nhóm ngay.
5. Mỗi người tự viết mục cá nhân của mình trong `TEAM.md` (phần việc, đóng góp cụ thể, bằng chứng: file, commit, lệnh chạy lại).
6. Ai dùng AI coding assistant thì ghi một dòng trong mục cá nhân và trong README.
