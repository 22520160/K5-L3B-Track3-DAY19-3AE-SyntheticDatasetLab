"""In doan so lieu cho README tu stats.json (va cac file di kem). KHONG go tay so.

    python report.py                                   # doc data/stats.json
    python report.py --compare data/v1/scored.jsonl    # them doan v1 -> v2
    python report.py --review data/review.csv          # them ket qua cham tay
Ghi ra man hinh va data/report.md; dan nguyen doan do vao README.
"""
import argparse
import json
import os
import sys
from collections import Counter

from review_sample import load_review

sys.stdout.reconfigure(encoding="utf-8")  # console Windows mac dinh cp1252, khong in duoc tieng Viet


def pct(a, b):
    return f"{a}/{b} = {100 * a / b:.1f}%" if b else f"{a}/0"


def short(s, n=90):
    s = " ".join((s or "").split())
    return (s[: n - 1] + "…") if len(s) > n else s


def load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def section_stats(st):
    c, fu = st["config"], st["funnel"]
    out = [f"### Số liệu (sinh tự động bởi `report.py` từ `{st['raw_file']}`, "
           f"verifier `{st['verifier_version']}`)", "",
           f"Cấu hình: model {', '.join(f'`{m}`' for m in c['models'])}; "
           f"temperature {', '.join(map(str, c['temperatures']))}; "
           f"{', '.join(map(str, c['k_per_task']))} lượt/task; seed {c['seed_min']}–{c['seed_max']}. "
           f"Chạy lại: `bash run_all.sh`.", "",
           "| Tầng | Số lượt |", "|---|--:|",
           f"| Sinh (model trả lời) | {fu['generated']} |",
           f"| Tách được SQL | {fu['sql_extracted']} |",
           f"| Verifier PASS | {fu['pass']} |",
           f"| Giữ sau dedupe (cùng task + cùng SQL chuẩn hoá) | {fu['kept_after_dedupe']} |", "",
           f"Lỗi gọi model (không có trong raw, đã chạy lại): {st['model_call_errors_not_in_raw']}.", ""]
    for m, s in st["by_model"].items():
        out += [f"**`{m}`**: pass rate {pct(s['pass'], s['attempts'])}. "
                f"{s['tasks']} task: toàn PASS {s['tasks_all_pass']}, toàn FAIL {s['tasks_all_fail']}, "
                f"vừa PASS vừa FAIL {s['tasks_mixed_pass_fail']}.", "",
                "| Mức | Lượt | PASS | Pass rate |", "|---|--:|--:|--:|"]
        for lv, d in s["by_level"].items():
            out.append(f"| {lv} | {d['attempts']} | {d['pass']} | {100 * d['pass_rate']:.1f}% |")
        out += ["", "| Lý do FAIL | Số lượt |", "|---|--:|"]
        out += [f"| `{k}` | {v} |" for k, v in s["fail_reasons"].items()] or ["| (không có) | 0 |"]
        out.append("")
    return out


def section_rejected(path):
    rows = load_jsonl(path)
    out = ["### Vài mẫu bị loại (từ `data/rejected_samples.jsonl`)", "",
           "| Task | Câu hỏi | SQL của model | Lý do |", "|---|---|---|---|"]
    seen = set()
    for r in rows:  # mot mau moi ma ly do
        code = r["reason"].split(":", 1)[0]
        if code in seen:
            continue
        seen.add(code)
        out.append(f"| {r['task_id']} | {short(r['question'], 60)} | "
                   f"`{short(r['sql'] or '(không có)', 80).replace('|', '¦')}` | "
                   f"{short(r['reason'], 70).replace('|', '¦')} |")
    return out + [""]


def section_compare(old_path, new_path):
    key = lambda r: (r["model"], r["temperature"], r["seed"], r["attempt"])
    old = {key(r): r for r in load_jsonl(old_path)}
    new = {key(r): r for r in load_jsonl(new_path)}
    common = old.keys() & new.keys()
    tr = Counter((old[k]["verdict"], new[k]["verdict"]) for k in common)
    v_old = next(iter(old.values()))["verifier_version"] if old else "?"
    v_new = next(iter(new.values()))["verifier_version"] if new else "?"
    p_old = sum(1 for k in common if old[k]["verdict"] == "PASS")
    p_new = sum(1 for k in common if new[k]["verdict"] == "PASS")
    out = [f"### Chấm lại toàn bộ: `{v_old}` → `{v_new}` ({len(common)} lượt chung)", "",
           f"PASS: {p_old} → {p_new}. PASS→FAIL: {tr[('PASS', 'FAIL')]}, "
           f"FAIL→PASS: {tr[('FAIL', 'PASS')]}.", ""]
    flipped = [k for k in common if old[k]["verdict"] == "PASS" and new[k]["verdict"] == "FAIL"]
    if flipped:
        out += ["| Task | SQL | Lý do mới |", "|---|---|---|"]
        for k in sorted(flipped)[:5]:
            r = new[k]
            out.append(f"| {r['task_id']} | `{short(r['sql'], 80).replace('|', '¦')}` | "
                       f"{short(r['reason'], 70).replace('|', '¦')} |")
        out.append("")
    return out


def section_review(path, scored_path):
    rows = load_review(path, scored_path)
    if not rows:
        return ["### Chấm tay", "", f"Chưa chấm: `{path}` chưa có dòng nào điền `human_label`.", ""]
    agree =[r for r in rows if r["human_label"] == r["verdict"]]
    out = ["### Chấm tay", "",
           f"Rút ngẫu nhiên (`review_sample.py`, seed 0), người chấm không thấy kết quả verifier: "
           f"verifier đồng ý với người {pct(len(agree), len(rows))}.", ""]
    for r in rows:
        if r["human_label"] != r["verdict"]:
            out.append(f"- Lệch ở #{r['id']} {r['task_id']} lần {r['attempt']}: verifier {r['verdict']}, "
                       f"người {r['human_label']}. {r['note']}")
    return out + [""]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="data")
    ap.add_argument("--compare", help="scored.jsonl cua verifier cu, vi du data/v1/scored.jsonl")
    ap.add_argument("--review", help="review.csv da dien human_label")
    ap.add_argument("--out", default=None, help="mac dinh <dir>/report.md")
    a = ap.parse_args()

    with open(os.path.join(a.dir, "stats.json"), encoding="utf-8") as f:
        st = json.load(f)
    lines = section_stats(st)
    rej = os.path.join(a.dir, "rejected_samples.jsonl")
    if os.path.exists(rej):
        lines += section_rejected(rej)
    if a.compare:
        lines += section_compare(a.compare, os.path.join(a.dir, "scored.jsonl"))
    if a.review:
        lines += section_review(a.review, os.path.join(a.dir, "scored.jsonl"))

    text = "\n".join(lines)
    out = a.out or os.path.join(a.dir, "report.md")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(text + "\n")
    print(text)
    print(f"\n(-> {out})")


if __name__ == "__main__":
    main()
