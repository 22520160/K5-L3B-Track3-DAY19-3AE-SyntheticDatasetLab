"""Cham va loc: doc raw.jsonl, goi verifier, ghi dataset + stats.json.

Moi con so trong README phai lay tu stats.json do file nay sinh ra.

    python score.py --raw data/raw.jsonl --outdir data
Ra:
    scored.jsonl            moi luot + verdict, reason, verifier_version
    kept.jsonl              mau PASS, da dedupe (cung task + cung SQL da chuan hoa)
    rejected_samples.jsonl  toi da --per-reason mau FAIL cho moi ma ly do
    stats.json              so lieu
"""
import argparse
import json
import os
import re
from collections import Counter, defaultdict

import verifier
from env import reset


def normalize_sql(sql: str) -> str:
    s = re.sub(r"\s+", " ", sql.strip().lower())
    return s.rstrip("; ").strip()


def reason_code(reason: str) -> str:
    return reason.split(":", 1)[0].strip()


def load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def score_row(row, verify_fn=None, verifier_version=None):
    if verify_fn is None:
        verify_fn = verifier.verify
    if verifier_version is None:
        verifier_version = verifier.VERSION
    task = reset(row["seed"])
    if task["task_id"] != row["task_id"]:
        raise SystemExit(f"reset({row['seed']}) ra task_id {task['task_id']} != "
                         f"{row['task_id']} trong raw: env da doi, can sinh lai du lieu.")
    try:
        res = verify_fn(task, row["sql"])
    except Exception as e:  # verifier khong duoc crash; neu crash thi dem rieng, tinh FAIL
        res = {"verdict": "FAIL", "reason": f"verifier_crash: {type(e).__name__}: {e}"}
    return {**row, "question": task["question"], "ref_sql": task["ref_sql"],
            "verdict": res["verdict"], "reason": res["reason"],
            "verifier_version": verifier_version}


def group_stats(rows):
    """So lieu cho mot nhom luot (vi du mot model)."""
    n = len(rows)
    n_sql = sum(1 for r in rows if r["sql"])
    passed = [r for r in rows if r["verdict"] == "PASS"]

    by_task = defaultdict(list)
    for r in rows:
        by_task[r["task_id"]].append(r["verdict"] == "PASS")
    all_pass = sum(1 for v in by_task.values() if all(v))
    all_fail = sum(1 for v in by_task.values() if not any(v))

    by_level = defaultdict(lambda: [0, 0])
    for r in rows:
        by_level[r["level"]][0] += 1
        by_level[r["level"]][1] += r["verdict"] == "PASS"

    return {
        "attempts": n,
        "sql_extracted": n_sql,
        "pass": len(passed),
        "pass_rate": round(len(passed) / n, 4) if n else None,
        "tasks": len(by_task),
        "tasks_all_pass": all_pass,
        "tasks_all_fail": all_fail,
        "tasks_mixed_pass_fail": len(by_task) - all_pass - all_fail,
        "fail_reasons": dict(Counter(reason_code(r["reason"]) for r in rows
                                     if r["verdict"] == "FAIL").most_common()),
        "by_level": {str(lv): {"attempts": a, "pass": p, "pass_rate": round(p / a, 4)}
                     for lv, (a, p) in sorted(by_level.items())},
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="data/raw.jsonl")
    ap.add_argument("--outdir", default="data")
    ap.add_argument("--per-reason", type=int, default=3)
    ap.add_argument("--verifier-version", choices=("v1", "v2"), default=verifier.VERSION)
    args = ap.parse_args()
    os.makedirs(args.outdir, exist_ok=True)

    if args.verifier_version == verifier.V1_VERSION:
        verify_fn = verifier.verify_v1
        verifier_version = verifier.V1_VERSION
    else:
        verify_fn = verifier.verify
        verifier_version = verifier.VERSION

    raw = load_jsonl(args.raw)
    scored = [score_row(r, verify_fn, verifier_version) for r in raw]

    kept, seen = [], set()
    for r in scored:
        if r["verdict"] != "PASS":
            continue
        key = (r["task_id"], normalize_sql(r["sql"]))
        if key in seen:
            continue
        seen.add(key)
        kept.append(r)

    rejected, per = [], Counter()
    for r in scored:
        if r["verdict"] == "FAIL":
            code = reason_code(r["reason"])
            if per[code] < args.per_reason:
                per[code] += 1
                rejected.append(r)

    errors_path = args.raw + ".errors.jsonl"
    gen_errors = len(load_jsonl(errors_path)) if os.path.exists(errors_path) else 0

    by_model = defaultdict(list)
    for r in scored:
        by_model[r["model"]].append(r)

    stats = {
        "raw_file": args.raw,
        "verifier_version": verifier_version,
        "config": {
            "models": sorted(by_model),
            "temperatures": sorted({r["temperature"] for r in scored}),
            # cac gia tri so luot/task xuat hien (thuong chi mot gia tri, vi du [4])
            "k_per_task": sorted(set(Counter((r["model"], r["task_id"])
                                             for r in scored).values())),
            "seed_min": min((r["seed"] for r in scored), default=None),
            "seed_max": max((r["seed"] for r in scored), default=None),
        },
        "funnel": {
            "generated": len(scored),
            "sql_extracted": sum(1 for r in scored if r["sql"]),
            "pass": sum(1 for r in scored if r["verdict"] == "PASS"),
            "kept_after_dedupe": len(kept),
            "rejected_samples_saved": len(rejected),
        },
        "model_call_errors_not_in_raw": gen_errors,
        "by_model": {m: group_stats(rs) for m, rs in sorted(by_model.items())},
    }

    write_jsonl(os.path.join(args.outdir, "scored.jsonl"), scored)
    write_jsonl(os.path.join(args.outdir, "kept.jsonl"), kept)
    write_jsonl(os.path.join(args.outdir, "rejected_samples.jsonl"), rejected)
    with open(os.path.join(args.outdir, "stats.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)

    fu = stats["funnel"]
    print(f"verifier {verifier_version} | sinh {fu['generated']} -> tach duoc SQL "
          f"{fu['sql_extracted']} -> PASS {fu['pass']} -> giu sau dedupe {fu['kept_after_dedupe']}")
    for m, s in stats["by_model"].items():
        print(f"  {m}: pass_rate {s['pass_rate']} | task: {s['tasks']} "
              f"(toan PASS {s['tasks_all_pass']}, toan FAIL {s['tasks_all_fail']}, "
              f"vua PASS vua FAIL {s['tasks_mixed_pass_fail']}) | ly do FAIL {s['fail_reasons']}")
    print(f"-> {os.path.join(args.outdir, 'stats.json')}")


if __name__ == "__main__":
    main()
