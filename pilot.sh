#!/usr/bin/env bash
# Chay thu (phut 45): 10 task x 4 luot voi tung model, in pass rate canh nhau de chon model.
# Muc tieu: chon model co pass rate ~0.3-0.7 va nhieu task "vua PASS vua FAIL".
#   bash pilot.sh
#   MODELS="qwen2.5:1.5b-instruct" SEEDS=0-4 K=2 bash pilot.sh   # doi cau hinh
# Ket qua de rieng o data/pilot/, khong lan vao dataset chinh.
set -euo pipefail
cd "$(dirname "$0")"

MODELS="${MODELS:-qwen2.5:1.5b-instruct qwen2.5:7b-instruct}"
SEEDS="${SEEDS:-0-9}"
K="${K:-4}"
TEMPERATURE="${TEMPERATURE:-0.8}"
OUTDIR="${OUTDIR:-data/pilot}"

for m in $MODELS; do
  name="${m//[:.]/_}"
  echo "== $m"
  python generate.py --model "$m" --seeds "$SEEDS" --k "$K" --temperature "$TEMPERATURE" \
    --out "$OUTDIR/raw_$name.jsonl"
  python score.py --raw "$OUTDIR/raw_$name.jsonl" --outdir "$OUTDIR/$name"
done

echo
echo "== Tom tat pilot (seed $SEEDS, k=$K, temperature $TEMPERATURE)"
python - "$OUTDIR" <<'EOF'
import glob, json, os, sys
print(f"{'model':28} {'pass rate':>14} {'toan PASS':>10} {'toan FAIL':>10} {'vua PASS/FAIL':>14}")
for p in sorted(glob.glob(os.path.join(sys.argv[1], "*", "stats.json"))):
    for m, s in json.load(open(p, encoding="utf-8"))["by_model"].items():
        rate = f"{s['pass']}/{s['attempts']} ({100*s['pass_rate']:.0f}%)"
        print(f"{m:28} {rate:>14} {s['tasks_all_pass']:>10} {s['tasks_all_fail']:>10} "
              f"{s['tasks_mixed_pass_fail']:>14}")
EOF
