#!/usr/bin/env bash
# Join the scenes, the sound and the subtitles into the finished files in video/out.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p out
title() { python3 -c "import json,sys; print(json.load(open('build/timing.json'))[sys.argv[1]]['title'])" "$1"; }
for video in caseforge-demo caseforge-promo; do
  : > "build/$video.txt"
  for scene in $(ls build/"$video"-??.mp4); do echo "file '$(basename "$scene")'" >> "build/$video.txt"; done
  # Two passes for the usual loudness of web video: -14 LUFS, peaks below -1.5 dB.
  measured=$(ffmpeg -hide_banner -i "build/$video.wav" -af loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json -f null - 2>&1 | sed -n '/^{/,/^}/p')
  value() { python3 -c "import json,sys; print(json.loads(sys.argv[1])[sys.argv[2]])" "$measured" "$1"; }
  ffmpeg -y -loglevel error -f concat -i "build/$video.txt" -i "build/$video.wav" -i "build/$video.srt" \
    -map 0:v -map 1:a -map 2:s \
    -c:v libx264 -preset slow -crf 19 -profile:v high -level 4.0 -pix_fmt yuv420p \
    -color_primaries bt709 -color_trc bt709 -colorspace bt709 -r 30 \
    -af "loudnorm=I=-14:TP=-1.5:LRA=11:measured_I=$(value input_i):measured_TP=$(value input_tp):measured_LRA=$(value input_lra):measured_thresh=$(value input_thresh):offset=$(value target_offset):linear=true" \
    -ar 48000 -c:a aac -b:a 192k -c:s mov_text -metadata:s:s:0 language=eng -metadata:s:a:0 language=eng \
    -metadata title="$(title "$video")" -movflags +faststart "out/$video.mp4"
  cp "build/$video.srt" "build/$video.vtt" out/
done
ls -l out
