# Team

LAB 19 · Dataset từ environment của bạn. Nhóm 1–3 người · 105 phút trong buổi · nộp 12:45–13:00.

Hai phần: **environment** (task + verifier) và **dataset** (sinh → chấm → lọc). Nộp ba thứ: code, dataset, README một trang. Cách chấm: [RUBRIC.md](RUBRIC.md).

## Thông tin nhóm

- Tên nhóm (`TenNhom`, không dấu, không khoảng trắng): `3AE`
- Lớp: `L3B`
- Nơi nộp (repo, notebook hoặc thư mục; hình thức tự do, miễn người khác mở ra và hiểu được): https://github.com/22520160/K5-L3B-Track3-DAY19-3AE-SyntheticDatasetLab
- Task nhóm chọn: Text-to-SQL trên SQLite nhỏ. Model nhận schema + câu hỏi, trả về một câu SQL; verifier chạy SQL trên hai snapshot DB (cùng schema, khác dữ liệu) và so kết quả với SQL đáp án.

## Thành viên

Họ tên đầy đủ và MSSV của mọi thành viên. Nhóm một người chỉ điền dòng 1; nhóm hai người để trống dòng 3.

Vai do nhóm tự chia theo hai phần của lab:

- **Environment:** task, `reset` / action / `step`, chỗ model làm việc.
- **Verifier:** code trả PASS hoặc FAIL kèm lý do, và một ca đã thử lừa verifier (kết quả, và cách vá nếu lách được).
- **Dataset và README:** số lượt sinh, số giữ, vài mẫu bị loại kèm lý do, giới hạn còn thiếu.

| STT | Họ và tên | MSSV | Vai |
| --: | --------- | ---- | --- |
|   1 | Hoàng Xuân Lĩnh | 2A202604017 | Environment |
|   2 | Phạm Lê Chuẩn | 2A202603784 | Verifier |
|   3 | Ngô Chí Vĩnh | 2A202603724 | Dataset và README |

## Cá nhân

Mỗi thành viên tự viết một mục bên dưới (chép mẫu, đổi tiêu đề thành họ tên không dấu và MSSV, ví dụ `## NguyenVanAn-20241234`).

## HoangXuanLinh-2A202604017

### Phần việc phụ trách

Phần 1 · environment: `env.py`, `tasks.py`, `tests/test_env.py`, `tests/golden_tasks.json`. Chấm tay 15 mẫu (`reviewer = Linh` trong `data/review.csv`).

### Đóng góp cụ thể

- `tasks.py`: sinh DB SQLite 3 bảng `customers`, `products`, `orders` (mỗi bảng 10–30 dòng) bằng `random.Random(seed)`; tên khách, tên sản phẩm, giá là duy nhất để `ORDER BY` không hoà. 15 template câu hỏi chia 3 mức (mức 1 lọc `WHERE` / `ORDER BY … LIMIT`, mức 2 aggregate `COUNT/SUM/AVG/GROUP BY/HAVING`, mức 3 `JOIN` 2–3 bảng), mỗi template có `ref_sql`. Câu hỏi chỉ kèm schema, không kèm dữ liệu.
- Snapshot B sinh từ `seed + 10000` (cùng schema, khác dữ liệu). Khi tạo task, `reset` chỉ nhận tham số làm `ref_sql` chạy được, không rỗng trên cả A và B, không hoà ở chỗ cắt `LIMIT`, và đáp án A khác B, nên model chép cứng kết quả của A luôn FAIL trên B.
- `env.py`: `reset(seed)` tất định; `step(task, sql, snapshot)` chạy đúng một câu SQL trên DB mới trong bộ nhớ, khoá read-only (`PRAGMA query_only` + authorizer chỉ cho đọc, chặn `DELETE/DROP/UPDATE/ATTACH/PRAGMA`), timeout 2 s, không bao giờ ném exception. Thêm `task["order_matters"]` và `step()["columns"]` để verifier quyết định so thứ tự và kiểm thừa cột.
- `tests/test_env.py`: `ref_sql` chạy đúng, không rỗng, A khác B trên seed 0–199; chặn ghi, nhiều câu lệnh, vòng lặp vô hạn, input rác. `tests/golden_tasks.json` đóng băng `reset(seed)` sau khi đã sinh dữ liệu (đổi template hay `LEVEL_WEIGHTS` thì test fail), khớp với kiểm tra `task_id` trong `score.py`.
- Sau khi chạy thử, đề xuất giữ nguyên `LEVEL_WEIGHTS` vì mức 2 và mức 3 có pass rate gần nhau, đổi tỉ lệ không làm task khó hơn mà còn buộc sinh lại dữ liệu.
- Dùng AI coding assistant (Claude Code) hỗ trợ viết `env.py`, `tasks.py` và test; đã đọc, chạy thử và giải thích được logic.

### Bằng chứng

- Commit: `60abc2e` (env, 15 template, snapshot B, test), `45b495c` (golden test, mục Environment trong README).
- Chạy lại: `python -m pytest tests/ -q` (test env + verifier đều pass); xem task mẫu: `python env.py 0 5`.
- Chấm tay: 15 dòng `reviewer = Linh` trong `data/review.csv`; tỉ lệ đồng ý: `python review_sample.py --check data/review.csv`.

## PhamLeChuan-2A202603784

### Phần việc phụ trách

Phần 1 · verifier: `verifier.py`, `redteam.py`; thêm lựa chọn chấm v1/v2 trong `score.py`.

### Đóng góp cụ thể

- Viết `verify_v1` làm bản đối chiếu; triển khai v2 kiểm tra một câu `SELECT`/`WITH` chỉ đọc, timeout, snapshot A/B, số cột, thứ tự kết quả và làm tròn số thực. Mọi reason dùng dạng `<mã>: <chi tiết>`.
- Viết `redteam.py` thử hardcode kết quả, side effect, nhiều câu lệnh, SQL rỗng/sai định dạng, truy vấn đệ quy, thừa cột, sai thứ tự và làm tròn.
- Chấm lại 160 lượt bằng cả hai phiên bản: v1 và v2 đều PASS 128 lượt, không có lượt đổi verdict. Chấm tay 15 mẫu của mình: 11 PASS, 4 FAIL; ghi chú trường hợp `LEFT JOIN` ở dòng 17 trong `data/review.csv`.
- Dùng GitHub Copilot (AI coding assistant) hỗ trợ viết và kiểm tra verifier/red-team; đã xem lại code và chạy test.

### Bằng chứng

- Commit: `314f8cb` (v1), `f1668dd` (v2).
- Chạy thử red-team: `python redteam.py`; kiểm thử: `python -m pytest tests/ -q`.
- Chấm lại dataset: `python score.py --verifier-version v1 --raw data/raw.jsonl --outdir data/v1`, sau đó `python score.py --verifier-version v2 --raw data/raw.jsonl --outdir data`; so sánh bằng `python report.py --compare data/v1/scored.jsonl`.
- Chấm tay: `python review_sample.py --check data/review.csv`.

## NgoChiVinh-2A202603724

### Phần việc phụ trách

Phần 2 (sinh, chấm, lọc) và README: `generate.py`, `score.py`, `report.py`, `review_sample.py`, `pilot.sh`, `run_all.sh`, `README.md`, thư mục `data/`.
Ban đầu đặt `env.py` / `verifier.py` bản tạm để pipeline chạy được sớm; Lĩnh và Chuẩn đã/sẽ thay bằng bản thật.

### Đóng góp cụ thể

- `generate.py`: gọi model qua Ollama (local), mỗi task `k` lượt, ghi `data/raw.jsonl` gồm prompt, output, SQL tách được, model, temperature, seed sinh (`seed*1000+attempt`). Sinh tách khỏi chấm: đổi verifier chỉ cần chấm lại, không gọi model lại. Lỗi gọi model ghi ra file riêng và được chạy lại, không trộn vào dữ liệu.
- `score.py`: chấm từng lượt bằng `verifier.verify`, dedupe mẫu PASS (cùng task + cùng SQL đã chuẩn hoá) → `kept.jsonl`, giữ vài mẫu FAIL mỗi mã lý do → `rejected_samples.jsonl`, mọi số liệu → `stats.json`.
- `report.py`: sinh đoạn số liệu cho README từ `stats.json` (không gõ tay số), so sánh verifier cũ → mới, kết quả chấm tay.
- Chạy thử chọn model (seed 0–9, 4 lượt/task, temperature 0.8; chấm lại bằng v2 ra cùng số): `qwen2.5:1.5b-instruct` PASS 31/40, có 4/10 task vừa PASS vừa FAIL; `qwen2.5:7b-instruct` PASS 40/40, không task nào có FAIL → chọn 1.5b.
- Chạy đầy đủ: seed 0–39, 4 lượt/task, `qwen2.5:1.5b-instruct`. Sinh 160 lượt, tách được SQL 160, verifier v2 PASS 128, giữ 75 sau dedupe; loại 32 lượt (`sql_error` 22, chủ yếu model bịa tên cột; `wrong_result` 10). Chấm lại bằng v1 cũng ra 128 PASS: v2 không đổi kết quả nào trên dữ liệu thật.
- `run_all.sh` chạy một lệnh từ sinh → chấm v1 → chấm v2 → `report.md`; `review_sample.py` rút 30 mẫu chấm tay không kèm kết quả verifier (chấm mù).
- Dùng AI coding assistant (Claude Code) hỗ trợ viết `generate.py`, `score.py`, `report.py`, `review_sample.py`, `pilot.sh`, `run_all.sh`; đã đọc, chạy thử và giải thích được logic.

### Bằng chứng

- Commit: `135b17a` (pipeline sinh/chấm), `39b1f53` (README khung, `report.py`, `pilot.sh`).
- Chạy thử: `bash pilot.sh` → `data/pilot/*/stats.json`.
- Chạy lại toàn bộ: `bash run_all.sh` → `data/stats.json`; in số liệu: `python report.py`.
- Phần chưa xong: không còn; mọi bước trong `run_all.sh` đã chạy, số liệu trong README sinh từ `data/report.md`.
