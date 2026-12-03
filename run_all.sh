#!/usr/bin/env bash
# Chay lai toan bo: sinh -> cham -> loc -> stats.json.
# Can Ollama dang chay va da co model. Doi cau hinh bang bien moi truong, vi du:
#   MODEL=qwen2.5:7b-instruct SEEDS=0-39 K=4 TEMPERATURE=0.8 bash run_all.sh
# generate.py bo qua cac luot da co trong raw.jsonl, nen chay lai khong goi model lai.
set -euo pipefail
cd "$(dirname "$0")"

MODEL="${MODEL:-qwen2.5:1.5b-instruct}"
SEEDS="${SEEDS:-0-39}"
K="${K:-4}"
TEMPERATURE="${TEMPERATURE:-0.8}"
RAW="${RAW:-data/raw.jsonl}"

python generate.py --model "$MODEL" --seeds "$SEEDS" --k "$K" --temperature "$TEMPERATURE" --out "$RAW"
python score.py --raw "$RAW" --outdir data
