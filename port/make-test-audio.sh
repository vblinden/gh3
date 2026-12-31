#!/bin/sh
# Test sounds for the hosts while the real songs are not built: a click every
# 500 ms in the song stem, one tone per stem, and two short effects. It does
# nothing if web/data already has a song list that is not this one.
set -eu
cd "$(dirname "$0")/web/data" 2>/dev/null || { mkdir -p "$(dirname "$0")/web/data"; cd "$(dirname "$0")/web/data"; }
LIST='[{"id":"test_one"},{"id":"test_two"},{"id":"test_three"}]'
if [ -f songs.json ] && [ "$(cat songs.json)" != "$LIST" ]; then echo "real songs.json present; left alone"; exit 0; fi
mkdir -p audio sfx
make() { ffmpeg -v error -y -f lavfi -i "aevalsrc=$3:s=44100:d=$2" -ac 2 -c:a vorbis -strict -2 -b:a 128k "$1"; }
CLICK='0.6*sin(2*PI*1500*t)*lt(mod(t\,0.5)\,0.02)'
i=0
for song in test_one test_two test_three; do
  make "audio/${song}_guitar.ogg" 30 "0.15*sin(2*PI*$((440 + i * 110))*t)"
  make "audio/${song}_song.ogg" 30 "$CLICK"
  make "audio/${song}_rhythm.ogg" 30 "0.1*sin(2*PI*$((110 + i * 55))*t)"
  make "audio/${song}_preview.ogg" 10 "0.2*sin(2*PI*$((330 + i * 165))*t)"
  i=$((i + 1))
done
make sfx/tick.ogg 0.05 '0.4*sin(2*PI*900*t)*exp(-60*t)'
make sfx/select.ogg 0.2 '0.4*sin(2*PI*660*t)*exp(-15*t)'
echo '["tick","select"]' > sfx.json
echo "$LIST" > songs.json
echo "test audio written"
