#!/bin/sh
# Time the script interpreter in a native release build. Run tools/build_qb.py first.
set -eu
cd "$(dirname "$0")/.."
export PATH="$HOME/.blood/bin:$PATH"
dir="$(pwd)/tmp/qbbench"
mkdir -p "$dir/src" "$dir/assets" tmp
export TMPDIR="$(pwd)/tmp"
printf 'Package { name: "qbbench" }\n' >"$dir/package.blood"
cp port/src/qb.blood port/src/screen.blood port/src/hud_gameplay.blood port/src/art_meta.blood tools/qb_bench.blood "$dir/src/"
cp port/assets/qb.bin "$dir/assets/"
cd "$dir"
blood build src/qb_bench.blood -o qbbench
./qbbench
