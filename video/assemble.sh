#!/usr/bin/env bash
# Join picture, sound and subtitles into the finished files in video/out.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p out
for film in "$@"; do
  name=caseforge-$film
  title=$(python3 -c "import json,sys; print(json.load(open('build/timing.json'))[sys.argv[1]]['title'])" "$film")
  for part in build/"$film"/part-?????.mp4; do echo "file '$film/$(basename "$part")'"; done > "build/$film.txt"
  # Two passes for the usual loudness of web video: -14 LUFS, peaks below -1.5 dB.
  measured=$(ffmpeg -hide_banner -i "build/$film.wav" -af loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json -f null - 2>&1 | sed -n '/^{/,/^}/p')
  value() { python3 -c "import json,sys; print(json.loads(sys.argv[1])[sys.argv[2]])" "$measured" "$1"; }
  ffmpeg -y -loglevel error -f concat -i "build/$film.txt" -i "build/$film.wav" -i "build/$film.srt" \
    -map 0:v -map 1:a -map 2:s \
    -c:v libx264 -preset slow -crf 21 -aq-mode 3 -profile:v high -level 4.0 -maxrate 14M -bufsize 20M -pix_fmt yuv420p \
    -color_primaries bt709 -color_trc bt709 -colorspace bt709 -r 30 \
    -af "loudnorm=I=-14:TP=-1.5:LRA=11:measured_I=$(value input_i):measured_TP=$(value input_tp):measured_LRA=$(value input_lra):measured_thresh=$(value input_thresh):offset=$(value target_offset):linear=true" \
    -ar 48000 -c:a aac -b:a 256k -c:s mov_text -metadata:s:s:0 language=eng -metadata:s:a:0 language=eng \
    -metadata title="$title" -metadata comment="Narration: synthetic voice" -movflags +faststart "out/$name.mp4"
  cp "build/$film.srt" "out/$name.srt"; cp "build/$film.vtt" "out/$name.vtt"
done
ls -l out
