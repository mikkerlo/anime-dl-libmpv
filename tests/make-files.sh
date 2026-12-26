#!/usr/bin/env bash
# Generates one small file for each format the library has to play. Needs an
# FFmpeg with encoders (Ubuntu's); the files are never published.
# Usage: tests/make-files.sh <directory>
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$1" && cd "$1"
V=(-f lavfi -i "testsrc2=size=320x180:rate=24:duration=4")
A=(-f lavfi -i "sine=frequency=440:sample_rate=48000:duration=4")
S=$'1\n00:00:00,200 --> 00:00:03,800\nПривет, мир\n'
printf '%s' "$S" > utf8.srt
printf '%s' "$S" | iconv -f UTF-8 -t CP1251 > cp1251.srt
ff() { ffmpeg -v error -nostdin -y "$@"; }
ff -i utf8.srt text.ass
ff -i utf8.srt text.vtt
X264=(-c:v libx264 -preset ultrafast -pix_fmt yuv420p)

ff "${V[@]}" "${A[@]}" "${X264[@]}" -c:a aac h264-aac.mp4
ff "${V[@]}" "${A[@]}" "${X264[@]}" -c:a aac h264-aac.ts
ff "${V[@]}" "${A[@]}" -c:v libx265 -x265-params log-level=error -tag:v hvc1 -c:a ac3 hevc-ac3.mp4
ff "${V[@]}" "${A[@]}" -i text.ass -map 0 -map 1 -map 2 -c:v libx265 -x265-params log-level=error -pix_fmt yuv420p10le -c:a flac -c:s ass hevc10-flac-ass.mkv
ff "${V[@]}" "${A[@]}" -i utf8.srt -map 0 -map 1 -map 2 "${X264[@]}" -c:a libopus -c:s srt h264-opus-srt.mkv
ff "${V[@]}" "${A[@]}" -i utf8.srt -map 0 -map 1 -map 2 "${X264[@]}" -c:a aac -c:s mov_text h264-aac-movtext.mp4
ff "${V[@]}" "${A[@]}" -i text.vtt -map 0 -map 1 -map 2 -c:v libvpx-vp9 -deadline realtime -cpu-used 8 -c:a libvorbis -c:s webvtt vp9-vorbis-vtt.mkv
ff "${V[@]}" "${A[@]}" -i utf8.srt -map 0 -map 1 -c:v libsvtav1 -preset 12 -svtav1-params progress=0 -c:a eac3 av1-eac3.mkv 2>/dev/null \
  || ff "${V[@]}" "${A[@]}" -c:v libaom-av1 -cpu-used 8 -usage realtime -c:a eac3 av1-eac3.mkv
ff "${V[@]}" "${A[@]}" "${X264[@]}" -c:a dca -strict -2 h264-dts.mkv
ff "${V[@]}" "${A[@]}" "${X264[@]}" -c:a truehd -strict -2 h264-truehd.mkv
ff "${V[@]}" "${A[@]}" "${X264[@]}" -c:a libmp3lame h264-mp3.mkv
for pcm in pcm_s16le pcm_s24le pcm_f32le; do ff "${V[@]}" "${A[@]}" "${X264[@]}" -c:a $pcm h264-$pcm.mkv; done

# Pictures instead of text, and a font only this file has: white boxes.
python3 "$HERE/make-pgs.py" box.sup
ff "${V[@]}" "${A[@]}" -i box.sup -map 0 -map 1 -map 2 "${X264[@]}" -c:a aac -c:s copy h264-aac-pgs.mkv
ff "${V[@]}" "${A[@]}" -i box.sup -map 0 -map 1 -map 2 "${X264[@]}" -c:a aac -c:s dvdsub -s:s 320x180 h264-aac-dvdsub.mkv
cat > box.ass <<'ASS'
[Script Info]
ScriptType: v4.00+
PlayResX: 320
PlayResY: 180

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: D,Test Box,40,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.20,0:00:03.80,D,,0,0,0,,{\pos(100,120)}ABC
ASS
ff "${V[@]}" "${A[@]}" -i box.ass -map 0 -map 1 -map 2 -attach "$HERE/box.ttf" -metadata:s:t mimetype=application/x-truetype-font "${X264[@]}" -c:a aac -c:s ass h264-aac-font.mkv
ls | wc -l
