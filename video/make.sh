#!/usr/bin/env bash
# Build both films from the recordings. See README.md for what has to be installed.
#   video/make.sh <path to FluidR3_GM.sf2>
set -euo pipefail
cd "$(dirname "$0")"
soundfont=$(realpath "${1:?path to FluidR3_GM.sf2}")
python narrate.py takes 1; python narrate.py cut
python narrate.py takes 3; python narrate.py cut   # further takes, only of lines that were not good yet
for film in demo promo; do
  node report.cjs "$film"
  node render.cjs film "$film"
  python sound.py "$film" "$soundfont"
done
node render.cjs thumbnails
./assemble.sh demo promo
