#!/bin/sh
# Run one career/reward create script or co-op flow case and draw what it
# made to tmp/careerpreview/career.bmp. Usage: tools/career_preview.sh CASE
set -eu
cd "$(dirname "$0")/.."
export PATH="$HOME/.blood/bin:$PATH"
dir="$(pwd)/tmp/careerpreview"
rm -rf "$dir"
mkdir -p "$dir/src" "$dir/assets"
export TMPDIR="$(pwd)/tmp"
cp port/package.blood "$dir/"
for f in port/src/*.blood; do
    case "$f" in *_tests.blood) ;; *) cp "$f" "$dir/src/" ;; esac
done
cp tools/career_preview.blood "$dir/src/"
cp port/assets/qb.bin port/assets/art.bin "$dir/assets/"
printf '%s' "${1:-difficulty}" >"$dir/case.txt"
root="$(pwd)"
cd "$dir"
blood build src/career_preview.blood -o careerpreview
./careerpreview >report.txt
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
    if line.startswith('E '):
        f = line.split()
        if len(f) >= 18:
            ident = int(f[2])
            if f[1] == '1' or f[1] == '2' or f[1] == '3':
                pass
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
    if len(f) < 18:
        print(line, end='')
        continue
    _e, kind, ident, parent, x, y, ux, uy, w, h, sx, sy, rot, z, a, shown, what = f[:17]
PY
