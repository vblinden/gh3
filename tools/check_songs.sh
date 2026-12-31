#!/bin/sh
# Play every song (or a range) on every difficulty with the bot, headless.
# Usage: tools/check_songs.sh [FIRST LAST [DIFF...]]   default: all 86, 0 1 2 3
# Run from the port/ directory: it reads port/assets/charts.bin and art.bin.
set -eu
ROOT=$(cd "$(dirname "$0")/.." && pwd)
export PATH="$HOME/.blood/bin:$PATH"
cd "$ROOT"
first=${1:-0}
last=${2:-85}
if [ $# -gt 2 ]; then shift 2; diffs="$*"; else diffs="0 1 2 3"; fi
mkdir -p tmp
case "$(uname -s)-$(uname -m)" in
  Darwin-arm64) T=macos-arm64 ;; Darwin-*) T=macos-x64 ;; *) T=linux-x64 ;;
esac
(cd port && blood build gh3 --target "$T" --emit staticlib -o "$ROOT/tmp/libgh3-check.a")
clang -O2 -I port/native -o tmp/check_songs tools/check_songs.c tmp/libgh3-check.a -lm -lpthread
cd port
exec "$ROOT/tmp/check_songs" "$first" "$last" $diffs
