#!/usr/bin/env bash
# Full pipeline: storyboard/timeline -> score + SFX -> parallel frame render -> final mp4.
#   ./build.sh                       built-in score -> output/buffett_snowball.mp4
#   BGM=we_never.m4a ./build.sh      the song as BGM; the whole timeline is laid on its beat grid
#                                    (see bgm.py for DISSOLVE_AT / TITLE_AT / END_AT / BGM_START / SPLICE)
#   AUDIO_ONLY=1 ./build.sh          re-make the soundtrack and remux it onto the existing video
set -euo pipefail
cd "$(dirname "$0")"
WORKERS=${WORKERS:-4}
OUT=${OUT:-output/buffett_snowball.mp4}
mkdir -p build output

[ -f fonts/NotoSerifCJKsc-Black.otf ] || ./fetch_fonts.sh
rm -f build/bgm_sync.json
if [ -n "${BGM:-}" ]; then python3 bgm.py analyze "$BGM" | tee build/bgm.log; fi
python3 prep.py > build/timeline.log
head -1 build/timeline.log
python3 audio.py
AF="acompressor=threshold=-22dB:ratio=2:attack=10:release=250:makeup=1.3,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000"

if [ -n "${AUDIO_ONLY:-}" ] && [ -f "$OUT" ]; then
  ffmpeg -y -loglevel error -i "$OUT" -i build/mix.wav -map 0:v -map 1:a -c:v copy \
    -af "$AF" -c:a aac -b:a 192k -movflags +faststart -shortest "$OUT.tmp.mp4" && mv "$OUT.tmp.mp4" "$OUT"
  ffprobe -v error -show_entries format=duration,size -of default=nw=1 "$OUT"; exit 0
fi

NF=$(python3 -c "import json;print(json.load(open('build/timeline.json'))['nF'])")
CHUNK=$(( (NF + WORKERS - 1) / WORKERS ))
rm -f build/seg_*.mp4 build/segs.txt
pids=()
for ((k=0; k<WORKERS; k++)); do
  s=$((k * CHUNK)); e=$(( (k + 1) * CHUNK )); (( e > NF )) && e=$NF
  node render/capture.js video "build/seg_$k.mp4" $s $e > "build/seg_$k.log" 2>&1 &
  pids+=($!)
  echo "file 'seg_$k.mp4'" >> build/segs.txt
done
for p in "${pids[@]}"; do wait "$p"; done

ffmpeg -y -loglevel error -f concat -safe 0 -i build/segs.txt -i build/mix.wav \
  -map 0:v -map 1:a -af "$AF" \
  -c:v libx264 -preset slow -crf 20 -pix_fmt yuv420p -r 60 \
  -c:a aac -b:a 192k -movflags +faststart -shortest "$OUT"
ffprobe -v error -show_entries format=duration,size -of default=nw=1 "$OUT"
