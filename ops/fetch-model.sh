#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/model.env"
dest=${1:?provide the model directory}
mkdir -p "$dest"
temp=$(mktemp "$dest/.model.XXXXXXXX")
trap 'rm -f "$temp"' EXIT
curl -fLsS --retry 3 "https://huggingface.co/$MODEL_REPO/resolve/$MODEL_REV/$MODEL_FILE" -o "$temp"
echo "$MODEL_SHA256  $temp" | sha256sum --check
chmod 0444 "$temp"
mv "$temp" "$dest/model.gguf"
