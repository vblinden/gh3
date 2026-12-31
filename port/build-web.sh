#!/bin/sh
set -eu
cd "$(dirname "$0")"
export PATH="$HOME/.blood/bin:$PATH"
blood build gh3 --target wasm32-unknown --emit cdylib -o web/gh3.wasm
mkdir -p web/data
for f in charts.bin art.bin stage.bin band.bin qb.bin; do
  if [ -f "assets/$f" ]; then cp "assets/$f" "web/data/$f"; fi
done
echo "Built web/gh3.wasm. Serve with: python3 -m http.server 8091 --directory $(pwd)/web"
