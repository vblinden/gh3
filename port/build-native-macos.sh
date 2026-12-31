#!/bin/sh
# Needs the Xcode command line tools, Blood, and SDL2 with pkg-config (brew install sdl2 pkg-config).
set -eu
cd "$(dirname "$0")"
export PATH="$HOME/.blood/bin:$PATH"
SRC="native/main.c native/host.c native/audio.c native/movie.c"
CFLAGS="-O2 -Wall -Wextra $(pkg-config --cflags sdl2)"
# The decoder is third-party code, built without the warnings.
clang -O2 -w -c -o native/libgh3vorbis.o native/stb_vorbis.c
clang -O2 -w -c -o native/libgh3image.o native/stb_image_impl.c
if [ "$(uname -m)" = "arm64" ]; then
  blood build gh3 --target macos-arm64 --emit staticlib -o native/libgh3.a
  clang $CFLAGS -o gh3-native $SRC native/libgh3vorbis.o native/libgh3image.o native/libgh3.a $(pkg-config --libs sdl2) -lm -lpthread
else
  blood build gh3 --target macos-x64 --emit cdylib -o native/libgh3.dylib
  clang $CFLAGS -o gh3-native $SRC native/libgh3vorbis.o native/libgh3image.o -Lnative -lgh3 $(pkg-config --libs sdl2) \
    -lm -lpthread -Wl,-rpath,@loader_path/native
fi
echo "Built $(pwd)/gh3-native (run from this folder)"
