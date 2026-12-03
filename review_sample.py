"""Cham tay de do verifier dong y voi nguoi bao nhieu.

1) Rut mau (seed co dinh, ai chay lai cung ra cung mau):
       python review_sample.py --n 30
   -> data/review.csv. File nay KHONG co ket qua cua verifier (cham mu):
   nguoi cham chi thay cau hoi, ref_sql va SQL cua model.
2) Moi nguoi cham cac dong co cot reviewer = ten minh: dien human_label = PASS neu SQL
   tra loi dung cau hoi (cung y nghia voi ref_sql), FAIL neu sai; ghi chu vao note neu phan van.
3) Tinh ti le dong y (ghep voi verdict trong data/scored.jsonl):
       python review_sample.py --check data/review.csv
"""
import argparse
import csv
import json
import random
import sys

sys.stdout.reconfigure(encoding="utf-8")

COLS = ["id", "reviewer", "task_id", "attempt", "model", "question", "ref_sql", "sql",
        "human_label", "note"]


def _key(r):
    return (r["task_id"], str(r["attempt"]), r["model"])


def load_scored(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def sample(args):
    rows = load_scored(args.scored)
    rng = random.Random(args.seed)
    picked = sorted(rng.sample(rows, min(args.n, len(rows))), key=lambda r: (r["seed"], r["attempt"]))
    reviewers = args.reviewers.split(",")
    per = -(-len(picked) // len(reviewers))  # chia deu, lam tron len
    with open(args.out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS, extrasaction="ignore")
        w.writeheader()
        for i, r in enumerate(picked):
            w.writerow({**r, "id": i + 1, "reviewer": reviewers[i // per],
                        "sql": r["sql"] or "(khong tach duoc SQL)",
                        "human_label": "", "note": ""})
    print(f"{len(picked)} mau (seed={args.seed}), chia cho {reviewers} -> {args.out}")


def load_review(path, scored_path="data/scored.jsonl"):
    """Cac dong da cham tay, ghep them verdict/reason cua verifier tu scored.jsonl."""
    scored = {_key(r): r for r in load_scored(scored_path)}
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["human_label"].strip()]
    for r in rows:
        s = scored[_key(r)]
        r["verdict"], r["reason"] = s["verdict"], s["reason"]
        r["human_label"] = r["human_label"].strip().upper()
    return rows


def check(path, scored_path):
    rows = load_review(path, scored_path)
    agree = [r for r in rows if r["human_label"] == r["verdict"]]
    print(f"Dong y {len(agree)}/{len(rows)} mau da cham tay")
    for r in rows:
        if r["human_label"] != r["verdict"]:
            print(f"  LECH #{r['id']} {r['task_id']} lan {r['attempt']}: verifier={r['verdict']} "
                  f"nguoi={r['human_label']} | {r['note']}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--scored", default="data/scored.jsonl")
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--reviewers", default="Linh,Chuan")
    ap.add_argument("--out", default="data/review.csv")
    ap.add_argument("--check")
    a = ap.parse_args()
    check(a.check, a.scored) if a.check else sample(a)
