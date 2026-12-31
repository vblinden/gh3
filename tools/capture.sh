#!/bin/sh
# Build native/capture.c against the current Blood core and run it from port/.
# Usage: tools/capture.sh [--no-build] [-s song] [-d diff] [-v venue] [-o dir] [-t ms,ms,...]
#        tools/capture.sh [--no-build] -m [-o dir] [-f frame,...] [-i "frame:KEY,..."]
# Writes BMP files and prints their paths; -o is relative to port/. Menu mode
# (-m) runs the main menu at 60 Hz from frame 1; KEY is UP, DOWN, LEFT, RIGHT,
# ENTER, ESC, START, SPACE or BOT (play the notes), with *n for frames held. -v selects a venue
# (z_party, z_dive, z_video, z_artdeco, z_prison, z_wikker, z_budokan, z_hell)
# instead of the song's tier venue.
set -eu
ROOT=$(cd "$(dirname "$0")/.." && pwd)
export PATH="$HOME/.blood/bin:$PATH"
cd "$ROOT/port"
if [ "${1:-}" = "--no-build" ]; then shift; else
  case "$(uname -s)-$(uname -m)" in
    Darwin-arm64) T=macos-arm64 ;; Darwin-*) T=macos-x64 ;; *) T=linux-x64 ;;
  esac
  blood build gh3 --target "$T" --emit staticlib -o native/libgh3.a
  clang -O2 -w -c -o native/libgh3image.o native/stb_image_impl.c
  clang -O2 -Wall -Wextra -o gh3-capture native/capture.c native/movie.c native/libgh3image.o native/libgh3.a -lm -lpthread
fi
exec ./gh3-capture "$@"
