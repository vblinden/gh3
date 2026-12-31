#!/usr/bin/env python3
"""Neversoft PAK/PAB archives (PS2 Guitar Hero III, little endian).

Header records, one after the other until the type `last` (QbKey of "last" or ".last"):
  u32 type (QbKey of the extension), u32 offset (from this record's start),
  u32 size, u32 pak key, u32 full name key, u32 short name key, u32 parent,
  u32 flags; with flag 0x20 a 160-byte file name follows.
Offsets past the end of the .pak.ps2 point into the .pab.ps2 beside it.

Usage: pak.py list FILE.pak.ps2 ... | extract OUTDIR FILE.pak.ps2 ...
"""
import os
import struct
import sys
import zlib

EXTENSIONS = '''.qb .mqb .sqb .dbg .tex .img .ska .ske .skin .skiv .last .cam .col .mcol .mdl .mdv .scn .scv .gap
.geom .fnt .fnv .fam .clt .ped .nav .nqb .oba .png .psm .psp .rag .rgn .rnb .shd .sky .snp .stex .table .tim .trkobj
.tvx .wav .wpc .wsk .wtx .xma .zqb .hkc .hkp .hka .hkt .jam .note .perf .gfx .bik 
.empty .pfx .pimg .qs .imv .pab .pak .raw .vag .txt .ps2'''.split()


def qbkey(s):
    """Neversoft checksum: CRC-32 without the final inversion, lower case, backslashes."""
    return zlib.crc32(s.lower().replace('/', '\\').encode('latin1')) ^ 0xFFFFFFFF


TYPES = {qbkey(e): e for e in EXTENSIONS}
LAST = {qbkey('last'), qbkey('.last')}


def read_pak(path):
    """Yield (type name, file name or '', keys, data) for every record."""
    pak = open(path, 'rb').read()
    if pak.startswith(b'\\\\Dummy file'):
        return  # <song>_sfx and <song>_gfx are placeholders on PS2
    pab_path = path.replace('.pak.', '.pab.')
    pab = open(pab_path, 'rb').read() if os.path.exists(pab_path) and pab_path != path else b''
    p = 0
    while p + 32 <= len(pak):
        typ, off, size, key, full, short, parent, flags = struct.unpack_from('<8I', pak, p)
        ext = TYPES.get(typ, f'.{typ:08x}')
        if typ in LAST:
            return
        name = ''
        step = 32
        if flags & 0x20:
            name = pak[p + 32:p + 192].split(b'\0')[0].decode('latin1')
            step = 192
        at = p + off
        data = pak[at:at + size] if at + size <= len(pak) else pab[at - len(pak):at - len(pak) + size]
        if len(data) != size:
            raise ValueError(f'{path}: record at {p:#x} runs past the end')
        yield ext, name, (key, full, short, parent, flags), data
        p += step
    raise ValueError(f'{path}: no end record')


def main():
    cmd, args = sys.argv[1], sys.argv[2:]
    out = args.pop(0) if cmd == 'extract' else None
    for path in args:
        for ext, name, keys, data in read_pak(path):
            if cmd == 'list':
                print(f'{os.path.basename(path)}\t{ext}\t{len(data)}\t{name}\t{keys[1]:08x}\t{keys[2]:08x}\t{keys[4]:#x}')
                continue
            base = os.path.basename(path).split('.')[0]
            rel = name.replace('\\', '/').strip('/') or f'{keys[1]:08x}_{keys[2]:08x}{ext}'
            root = os.path.realpath(os.path.join(out, base))
            dst = os.path.realpath(os.path.join(root, rel))
            if not dst.startswith(root + os.sep):
                raise SystemExit(f'{name}: outside {out}')
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            open(dst, 'wb').write(data)


if __name__ == '__main__':
    main()
