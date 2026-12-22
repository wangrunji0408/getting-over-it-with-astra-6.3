#!/usr/bin/env bash
# From the repository root: bash fastrec/render.sh [output.mp4]
set -euo pipefail

output=${1:-fastrec/Astra-6.3-HUD-square.mp4}
if [[ -e "$output" ]]; then
    echo "Output already exists: $output" >&2
    exit 1
fi

clang++ -std=c++20 -O3 fastrec/hud.cpp -o fastrec/hud \
    $(pkg-config --cflags --libs cairo librsvg-2.0)
python3 fastrec/hud_data.py

# Each BGRA frame contains two panels. End the overlays before the credits.
fastrec/hud | ffmpeg -hide_banner -loglevel warning -stats -n \
    -i fastrec/Astra-6.3-full-run.mp4 \
    -f rawvideo -pix_fmt bgra -s 640x320 -framerate 60 -i pipe:0 \
    -filter_complex "[1:v]split=2[a][b];[a]crop=320:320:0:0[l];[b]crop=320:320:320:0[r];[0:v][l]overlay=42:46:eof_action=pass:repeatlast=0[m];[m][r]overlay=W-w-42:46:eof_action=pass:repeatlast=0[out]" \
    -map "[out]" -map 0:a -c:v hevc_videotoolbox -b:v 6M -tag:v hvc1 \
    -g 120 -pix_fmt yuv420p -c:a copy -video_track_timescale 60000 \
    -movflags +faststart -metadata title="和 Astra6.3 一起掘地求升" "$output"
