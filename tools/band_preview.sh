#!/bin/sh
# Draw the test mannequin to tmp/bandpreview/frame*.bmp and print pose measurements of port/assets/band.bin, if there.
set -eu
cd "$(dirname "$0")/.."
export PATH="$HOME/.blood/bin:$PATH"
dir="$(pwd)/tmp/bandpreview"
mkdir -p "$dir/src" "$dir/assets"
export TMPDIR="$(pwd)/tmp"
printf 'Package { name: "bandpreview" }\n' >"$dir/package.blood"
# Of gh3.draw only the byte readers are needed; the rest of it wants the whole game.
{ printf 'namespace gh3.draw\n\n'; sed -n '/^pub fn rd_u16/,/^}/p;/^pub fn rd_u32/,/^}/p;/^pub fn rd_i32/,/^}/p' port/src/draw.blood; } >"$dir/src/draw.blood"
for f in band band_meta raster band_draw band_dummy; do cp "port/src/$f.blood" "$dir/src/"; done
cp tools/band_preview.blood "$dir/src/"
[ ! -f port/assets/band.bin ] || cp port/assets/band.bin "$dir/assets/"
cd "$dir"
blood build src/band_preview.blood -o bandpreview
./bandpreview
