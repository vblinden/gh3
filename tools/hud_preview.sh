#!/bin/sh
# Run the disc's HUD script and draw what it made to tmp/hudpreview/hud.bmp: element boxes, or with the argument
# `textured` the elements themselves. Add `gameplay` to first feed the example game state through update_score_fast.
# Run tools/build_qb.py and tools/build_art.py first.
set -eu
cd "$(dirname "$0")/.."
export PATH="$HOME/.blood/bin:$PATH"
dir="$(pwd)/tmp/hudpreview"
rm -rf "$dir"
mkdir -p "$dir/src" "$dir/assets"
export TMPDIR="$(pwd)/tmp"
cp port/package.blood "$dir/"
for f in port/src/*.blood; do
    case "$f" in *_tests.blood) ;; *) cp "$f" "$dir/src/" ;; esac
done
cp tools/hud_preview.blood "$dir/src/"
cp port/assets/qb.bin port/assets/art.bin "$dir/assets/"
for arg in "$@"; do
    case "$arg" in
        textured|gameplay) echo 1 >"$dir/$arg" ;;
        *) echo "usage: hud_preview.sh [textured] [gameplay]" >&2; exit 2 ;;
    esac
done
cd "$dir"
blood build src/hud_preview.blood -o hudpreview
./hudpreview >report.txt
# Name the images by the constants of art_meta.blood.
python3 - <<'PY'
import re
names = {int(i): n for n, i in re.findall(r'^pub const (\w+): u32 = (\d+)$', open('src/art_meta.blood').read(), re.M)
         if not n.startswith('FONT_') and n != 'IMAGE_COUNT'}
for line in open('report.txt'):
    f = line.split()
    if f[0] != 'E':
        print(line, end='')
        continue
    kind, ident, what, x, y, ux, uy, w, h, sx, rot, z, a, shown = f[1:]
    label = names.get(int(what), what) if kind == '1' else f'text {int(ident):08x}'
    print(f'{label:28} at {float(x):7.1f} {float(y):7.1f}  corner {float(ux):7.1f} {float(uy):7.1f}  '
          f'size {float(w):6.1f} x {float(h):6.1f}  scale {float(sx):.2f} rot {float(rot):6.1f} z {float(z):g} '
          f'alpha {float(a):.2f} {"" if shown == "true" else "(unseen)"}')
PY
