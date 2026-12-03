#!/usr/bin/env bash
# Chay lai toan bo: sinh -> cham bang v1 -> cham bang v2 -> report.md.
# Can Ollama dang chay va da co model. Doi cau hinh bang bien moi truong, vi du:
#   MODEL=qwen2.5:7b-instruct SEEDS=0-39 K=4 TEMPERATURE=0.8 bash run_all.sh
# generate.py bo qua cac luot da co trong raw.jsonl: voi data/raw.jsonl da commit,
# lenh nay KHONG goi model lai, chi cham lai va in lai so lieu.
set -euo pipefail
cd "$(dirname "$0")"

MODEL="${MODEL:-qwen2.5:1.5b-instruct}"
SEEDS="${SEEDS:-0-39}"
K="${K:-4}"
TEMPERATURE="${TEMPERATURE:-0.8}"
RAW="${RAW:-data/raw.jsonl}"

python generate.py --model "$MODEL" --seeds "$SEEDS" --k "$K" --temperature "$TEMPERATURE" --out "$RAW"
python score.py --verifier-version v1 --raw "$RAW" --outdir data/v1
python score.py --verifier-version v2 --raw "$RAW" --outdir data

# data/review.csv do nguoi cham tay dien; chi doc, khong bao gio ghi de.
if [ -f data/review.csv ]; then
  python report.py --compare data/v1/scored.jsonl --review data/review.csv
else
  python report.py --compare data/v1/scored.jsonl
fi
