"""Sinh du lieu: cho model chay nhieu luot tren moi task, ghi data/raw.jsonl.

KHONG goi verifier o day: sinh va cham tach rieng, nen doi verifier (v1 -> v2)
chi can chay lai score.py, khong phai goi model lai.

Vi du:
    python generate.py --model qwen2.5:1.5b-instruct --seeds 0-39 --k 4 --temperature 0.8
Chay lai cung lenh se bo qua cac luot da co trong file (resume).
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.request

from env import reset

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434/api/chat")

SYSTEM_PROMPT = (
    "You are an expert in SQLite. Answer the question with exactly one SQLite query. "
    "Put the query inside a single ```sql code block. Do not modify the database."
)


def build_prompt(task: dict) -> str:
    return f"Database schema:\n{task['schema_sql']}\n\nQuestion: {task['question']}"


_FENCE_SQL = re.compile(r"```sql\s*(.*?)```", re.S | re.I)
_FENCE_ANY = re.compile(r"```\s*(.*?)```", re.S)


def extract_sql(output: str):
    """Lay SQL tu output cua model. Tra None neu khong tach duoc."""
    if not output:
        return None
    for pat in (_FENCE_SQL, _FENCE_ANY):
        m = pat.search(output)
        if m and m.group(1).strip():
            return m.group(1).strip()
    text = output.strip()
    if re.match(r"(?i)^(select|with)\b", text):
        return text
    return None


def call_ollama(model: str, prompt: str, temperature: float, seed: int, timeout: int = 180) -> dict:
    body = {
        "model": model,
        "messages": [{"role": "system", "content": SYSTEM_PROMPT},
                     {"role": "user", "content": prompt}],
        "stream": False,
        "options": {"temperature": temperature, "seed": seed, "num_predict": 512},
    }
    req = urllib.request.Request(OLLAMA_URL, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read())


def parse_seeds(s: str):
    a, _, b = s.partition("-")
    return list(range(int(a), int(b or a) + 1))


def load_done(path: str):
    done = set()
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    r = json.loads(line)
                    done.add((r["model"], r["temperature"], r["seed"], r["attempt"]))
    return done


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="qwen2.5:1.5b-instruct")
    ap.add_argument("--seeds", default="0-39", help="khoang seed, vi du 0-39")
    ap.add_argument("--k", type=int, default=4, help="so luot moi task")
    ap.add_argument("--temperature", type=float, default=0.8)
    ap.add_argument("--out", default="data/raw.jsonl")
    args = ap.parse_args()

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    done = load_done(args.out)
    seeds = parse_seeds(args.seeds)
    total, new, errors = len(seeds) * args.k, 0, 0
    t0 = time.time()

    with open(args.out, "a", encoding="utf-8", newline="\n") as f:
        for seed in seeds:
            task = reset(seed)
            prompt = build_prompt(task)
            for attempt in range(args.k):
                if (args.model, args.temperature, seed, attempt) in done:
                    continue
                gen_seed = seed * 1000 + attempt  # co dinh -> chay lai ra cung output
                row = {"task_id": task["task_id"], "seed": seed, "level": task["level"],
                       "attempt": attempt, "model": args.model,
                       "temperature": args.temperature, "gen_seed": gen_seed,
                       "prompt": prompt}
                try:
                    resp = call_ollama(args.model, prompt, args.temperature, gen_seed)
                except Exception as e:
                    # Loi goi model (Ollama tat, timeout...): ghi ra file rieng, KHONG ghi vao
                    # raw.jsonl, de lan chay lai (resume) thu lai luot nay.
                    errors += 1
                    with open(args.out + ".errors.jsonl", "a", encoding="utf-8", newline="\n") as ef:
                        ef.write(json.dumps({**row, "gen_error": f"{type(e).__name__}: {e}"},
                                            ensure_ascii=False) + "\n")
                    continue
                output = resp["message"]["content"]
                row.update(output=output, sql=extract_sql(output),
                           eval_tokens=resp.get("eval_count"))
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                f.flush()
                new += 1
                print(f"\r{new} luot moi / {total} luot trong khoang seed "
                      f"(seed={seed} attempt={attempt}, {time.time() - t0:.0f}s)",
                      end="", file=sys.stderr)
    print(f"\nXong: {new} luot moi ghi vao {args.out}; {errors} loi goi model "
          f"(xem {args.out}.errors.jsonl, chay lai lenh de thu lai)", file=sys.stderr)


if __name__ == "__main__":
    main()
