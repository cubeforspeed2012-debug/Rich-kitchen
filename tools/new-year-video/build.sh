#!/usr/bin/env bash
# Новогодний ролик Rich Kitchen: кадры (three.js) + музыка (fluidsynth) → mp4
# Запуск: ./build.sh [голос.mp3]. Тайминг фраз голоса задан в mix.py (CFG)
# Нужны: node + playwright, python3 (numpy, scipy, mido), ffmpeg, fluidsynth, fluid-soundfont-gm
set -euo pipefail
[ $# -gt 0 ] && VOICE="$(realpath "$1")"
cd "$(dirname "$0")"
npm i --no-save three@0.170 esbuild
npx esbuild src/scene.js --bundle --minify --outfile=src/bundle.js
mkdir -p frames out
pids=(); for k in 0 1 2 3; do node render.js frames $((k*132)) $(( k==3 ? 525 : (k+1)*132 )) 1 30 frames & pids+=($!); done
for p in "${pids[@]}"; do wait "$p"; done
python3 music.py
ffmpeg -y -v error -i raw.wav -af loudnorm=I=-15:TP=-2:LRA=9 -ar 48000 audio.wav
if [ $# -gt 0 ]; then
  ffmpeg -y -v error -i "$VOICE" -ac 1 -ar 48000 voice.wav
  python3 mix.py voice.wav audio.wav mix.wav
  ffmpeg -y -v error -i mix.wav -af loudnorm=I=-15:TP=-2:LRA=11 -ar 48000 audio.wav
fi
ffmpeg -y -v error -framerate 30 -i frames/%05d.jpg -i audio.wav -vf "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p" \
  -c:v libx264 -preset medium -crf 19 -maxrate 12M -bufsize 20M -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
  -c:a aac -b:a 192k -movflags +faststart rich-kitchen-2027.mp4
# Открытки (пост 4:5 и сторис 9:16): node render.js card → out/card-post.png, out/card-story.png
