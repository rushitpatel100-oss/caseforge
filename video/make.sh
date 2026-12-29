#!/usr/bin/env bash
# Build both videos from the recordings. See README.md for what has to be installed.
#   video/make.sh <folder with the Kokoro model files>
set -euo pipefail
cd "$(dirname "$0")"
python narrate.py "${1:?folder with kokoro-v1.0.onnx and voices-v1.0.bin}"
for video in caseforge-demo caseforge-promo; do node render.cjs video "$video"; done
node render.cjs thumbnails
python sound.py
./assemble.sh
