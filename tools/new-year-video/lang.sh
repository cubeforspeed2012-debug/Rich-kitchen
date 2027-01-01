#!/usr/bin/env bash
# ролик на другом языке: общий фон + слой надписей. ./lang.sh en [голос.mp3]
# Сначала ./build.sh (кадры и музыка). Тексты языков: TXT в src/scene.js
set -euo pipefail
[ $# -gt 1 ] && V="$(realpath "$2")"
cd "$(dirname "$0")"; mkdir -p base "t_$1" voice
for r in "153 246" "258 352" "381 525"; do LAYER=base node render.js frames $r 1 30 base; LAYER=text VLANG=$1 node render.js frames $r 1 30 "t_$1"; done
L=$1; d=c_$L; rm -rf $d; mkdir $d
python3 - <<P
from PIL import Image;Image.new('RGBA',(1080,1920),(0,0,0,0)).save('blank.png')
P
for i in $(seq 0 524); do n=$(printf %05d $i)
  if [ -f base/$n.jpg ]; then ln -s ../base/$n.jpg $d/$n.jpg; else ln -s ../frames/$n.jpg $d/$n.jpg; fi
  if [ -f t_$L/$n.png ]; then ln -s ../t_$L/$n.png $d/$n.png; else ln -s ../blank.png $d/$n.png; fi; done
A=audio.wav
if [ $# -gt 1 ]; then ffmpeg -y -v error -i "$V" -ac 1 -ar 48000 voice/$L.wav; python3 mix.py voice/$L.wav audio.wav voice/mix_$L.wav $L
  ffmpeg -y -v error -i voice/mix_$L.wav -af loudnorm=I=-15:TP=-2:LRA=11 -ar 48000 voice/final_$L.wav; A=voice/final_$L.wav; fi
ffmpeg -y -v error -framerate 30 -i $d/%05d.jpg -framerate 30 -i $d/%05d.png -i $A \
  -filter_complex "[0:v]format=gbrp[b];[1:v]format=gbrap[t];[b][t]overlay=format=gbrp,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[v]" -map "[v]" -map 2:a \
  -c:v libx264 -preset medium -crf 19 -maxrate 12M -bufsize 20M -colorspace bt709 -color_primaries bt709 -color_trc bt709 -c:a aac -b:a 192k -movflags +faststart rich-kitchen-2027-$L.mp4
