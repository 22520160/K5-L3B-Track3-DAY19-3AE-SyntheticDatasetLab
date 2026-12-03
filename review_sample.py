"""Cham tay de do verifier dong y voi nguoi bao nhieu.

1) Rut mau (seed co dinh, ai chay lai cung ra cung mau):
       python review_sample.py --scored data/scored.jsonl --n 30 --out data/review.csv
2) Nguoi 1 + Nguoi 2 mo data/review.csv, dien cot human_label = PASS hoac FAIL
   (tu doc cau hoi + SQL, KHONG nhin cot verdict truoc), them ghi chu neu lech.
3) Tinh ti le dong y:
       python review_sample.py --check data/review.csv
"""
import argparse
import csv
import json
import random

COLS = ["task_id", "attempt", "model", "question", "ref_sql", "sql",
        "verdict", "reason", "human_label", "note"]


def sample(args):
    with open(args.scored, encoding="utf-8") as f:
        rows = [json.loads(l) for l in f if l.strip()]
    rng = random.Random(args.seed)
    picked = rng.sample(rows, min(args.n, len(rows)))
    with open(args.out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS, extrasaction="ignore")
        w.writeheader()
        for r in picked:
            w.writerow({**r, "human_label": "", "note": ""})
    print(f"{len(picked)} mau (seed={args.seed}) -> {args.out}")


def check(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["human_label"].strip()]
    agree = [r for r in rows if r["human_label"].strip().upper() == r["verdict"]]
    print(f"Dong y {len(agree)}/{len(rows)} mau da cham tay")
    for r in rows:
        if r not in agree:
            print(f"  LECH {r['task_id']}#{r['attempt']}: verifier={r['verdict']} "
                  f"nguoi={r['human_label']} | {r['note']}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--scored", default="data/scored.jsonl")
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="data/review.csv")
    ap.add_argument("--check")
    a = ap.parse_args()
    check(a.check) if a.check else sample(a)
