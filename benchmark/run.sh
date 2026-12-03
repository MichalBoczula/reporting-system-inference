#!/usr/bin/env bash
set -euo pipefail
set -a
source ops/model.env
set +a
model_dir=${MODEL_DIR:-"$RUNNER_TEMP/rs-model"}
bash ops/fetch-model.sh "$model_dir"
runtime=$(docker run -d --rm -p 127.0.0.1::8080 -v "$model_dir:/weights:ro" "$RUNTIME_IMAGE" -m /weights/model.gguf --host 0.0.0.0 --port 8080 -c 4096 -np 2 -t 4 --no-repack -b 128 -ub 64)
trap 'docker logs --tail 8 "$runtime"; docker stop "$runtime" >/dev/null' EXIT
export BENCH_URL="http://$(docker port "$runtime" 8080/tcp)"
for _ in {1..120}; do
  if curl -fs "$BENCH_URL/health" >/dev/null; then break; fi
  sleep 1
done
curl -fsS "$BENCH_URL/health"
BENCH_PID=$(docker top "$runtime" -eo pid,comm | awk '/llama-server/{print $1; exit}')
export BENCH_PID
uv run --locked python benchmark/evaluate.py
