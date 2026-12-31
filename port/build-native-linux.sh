#!/bin/sh
# Needs clang, Blood, and SDL2 with pkg-config (libsdl2-dev).
set -eu
cd "$(dirname "$0")"
export PATH="$HOME/.blood/bin:$PATH"
blood build gh3 --target linux-x64 --emit staticlib -o native/libgh3.a
# The decoder is third-party code, built without the warnings.
clang -O2 -w -c -o native/libgh3vorbis.o native/stb_vorbis.c
clang -O2 -w -c -o native/libgh3image.o native/stb_image_impl.c
clang -O2 -Wall -Wextra $(pkg-config --cflags sdl2) -o gh3-native \
  native/main.c native/host.c native/audio.c native/movie.c native/libgh3vorbis.o native/libgh3image.o native/libgh3.a \
  $(pkg-config --libs sdl2) -lm -lpthread -ldl
echo "Built $(pwd)/gh3-native (run from this folder)"
