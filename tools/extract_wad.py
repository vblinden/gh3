#!/usr/bin/env python3
"""Extract a Neversoft HED/WAD pair (PS2 Guitar Hero III).

DATAP.HED is a list of entries until sector 0xFFFFFFFF:
  u32 sector (x 2048 = offset in the WAD), u32 size, NUL-terminated path padded to 4.

Usage: extract_wad.py disc/DATAP.HED disc/DATAP.WAD expanded [--list]
"""
import os
import struct
import sys

SECTOR = 2048


def entries(hed):
    p = 0
    while p + 8 <= len(hed):
        sector, size = struct.unpack_from('<II', hed, p)
        if sector == 0xFFFFFFFF:
            return
        end = hed.index(b'\0', p + 8)
        name = hed[p + 8:end].decode('latin1').replace('\\', '/').lstrip('/').lower()
        yield name, sector * SECTOR, size
        p = (end + 4) & ~3


def main():
    args = [a for a in sys.argv[1:] if a != '--list']
    hed, wad, out = args
    es = list(entries(open(hed, 'rb').read()))
    total = os.path.getsize(wad)
    root = os.path.realpath(out)
    with open(wad, 'rb') as f:
        for name, off, size in es:
            if off + size > total:
                raise SystemExit(f'{name}: runs past the end of the WAD')
            if '--list' in sys.argv:
                print(f'{off:10d} {size:10d} {name}')
                continue
            path = os.path.realpath(os.path.join(root, name))
            if not path.startswith(root + os.sep):
                raise SystemExit(f'{name}: outside {out}')
            os.makedirs(os.path.dirname(path), exist_ok=True)
            f.seek(off)
            with open(path, 'wb') as g:
                g.write(f.read(size))
    print(f'{len(es)} files, {sum(e[2] for e in es)} bytes', file=sys.stderr)


if __name__ == '__main__':
    main()
