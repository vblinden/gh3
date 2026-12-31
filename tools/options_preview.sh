#!/bin/sh
# Run the disc's options menu creation script and draw what it made to
# tmp/optionspreview/options.bmp: element boxes, or with `textured` the menu
# art and text. Run tools/build_qb.py and tools/build_art.py first.
set -eu
cd "$(dirname "$0")/.."
export PATH="$HOME/.blood/bin:$PATH"
dir="$(pwd)/tmp/optionspreview"
rm -rf "$dir"
mkdir -p "$dir/src" "$dir/assets"
export TMPDIR="$(pwd)/tmp"
cp port/package.blood "$dir/"
for f in port/src/*.blood; do
    case "$f" in *_tests.blood) ;; *) cp "$f" "$dir/src/" ;; esac
done
cp tools/options_preview.blood "$dir/src/"
cp port/assets/qb.bin port/assets/art.bin "$dir/assets/"
for arg in "$@"; do
    case "$arg" in
        textured) echo 1 >"$dir/textured" ;;
        *) echo "usage: options_preview.sh [textured]" >&2; exit 2 ;;
    esac
done
root="$(pwd)"
cd "$dir"
blood build src/options_preview.blood -o optionspreview
./optionspreview >report.txt
# Name the elements, textures and fonts by the QbKeys in expanded/names.tsv and
# the images by the constants of art_meta.blood.
python3 - "$dir" "$root" <<'PY'
import re, sys
dir, root = sys.argv[1], sys.argv[2]
names = {}
for line in open(f'{root}/expanded/names.tsv', errors='ignore'):
    parts = line.rstrip('\n').split('\t')
    if len(parts) == 2:
        try:
            names[int(parts[0], 16)] = parts[1]
        except ValueError:
            pass
art_names = {int(i): n for n, i in re.findall(
    r'^pub const (\w+): u32 = (\d+)$', open('src/art_meta.blood').read(), re.M)
    if not n.startswith('FONT_') and n != 'IMAGE_COUNT'}
text = {}
for line in open(f'{dir}/report.txt', errors='replace'):
    if line.startswith('T '):
        _, ident, body = line.split(' ', 2)
        text[int(ident)] = body.rstrip('\n')
for line in open(f'{dir}/report.txt', errors='replace'):
    f = line.split()
    if not f or f[0] == 'T':
        continue
    if f[0] != 'E':
        print(line, end='')
        continue
    _e, kind, ident, parent, x, y, ux, uy, w, h, sx, sy, rot, z, a, shown, what = f
    kind = int(kind); ident = int(ident); parent = int(parent); what = int(what)
    label = names.get(ident, f'0x{ident:08x}')
    plabel = names.get(parent, f'0x{parent:08x}') if parent else '-'
    if kind == 1:
        what_s = art_names.get(what, names.get(what, f'0x{what:08x}'))
    elif kind == 2:
        what_s = names.get(what, f'0x{what:08x}')
    else:
        what_s = ''
    extra = f' text {text[ident]!r}' if ident in text else ''
    print(f'{label:28} {["container","sprite","text","textblock","window","vmenu","hmenu","vscrollingmenu",
            "hscrollingmenu","element3d","viewport"][kind] if kind < 11 else kind} '
          f'parent {plabel:23} at {float(x):7.1f} {float(y):7.1f} corner {float(ux):7.1f} {float(uy):7.1f} '
          f'size {float(w):6.1f} x {float(h):6.1f} scale {float(sx):.2f},{float(sy):.2f} rot {float(rot):6.1f} '
          f'z {float(z):g} alpha {float(a):.2f} {what_s}{extra}{"" if shown == "true" else " (unseen)"}')
PY
