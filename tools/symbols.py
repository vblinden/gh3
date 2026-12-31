#!/usr/bin/env python3
"""Read the symbol tables left on the GH3 disc (gh3c.bin, localf.bin, skate7.bin).

count x {u32 address, u32 size, u32 name offset from the start of the file}, then
NUL-terminated names. The first record holds the count where its size should be.

Usage: symbols.py dump FILE.bin            address, size, name (tab separated)
       symbols.py ghidra FILE.bin          `name address f` lines for Ghidra's ImportSymbolsScript.py
       symbols.py match FILE.bin ELF       how many addresses are real function starts
"""
import struct
import sys


def read(path):
    d = open(path, 'rb').read()
    n, = struct.unpack_from('<I', d, 4)
    out = []
    for i in range(n):
        addr, size, off = struct.unpack_from('<III', d, 12 * i)
        size = size if i else 0
        out.append((addr, size, d[off:d.index(b'\0', off)].decode('latin1')))
    return out


def load(path):
    """Loadable segments of a 32-bit little-endian ELF: [(address, bytes)]."""
    d = open(path, 'rb').read()
    ph, = struct.unpack_from('<I', d, 28)
    step, n = struct.unpack_from('<HH', d, 42)
    segs = []
    for i in range(n):
        typ, off, va, _pa, fsize = struct.unpack_from('<5I', d, ph + i * step)
        if typ == 1 and fsize:
            segs.append((va, d[off:off + fsize]))
    return segs


def jal_targets(segs):
    """Every address some `jal` in the executable calls."""
    out = set()
    for va, data in segs:
        for i in range(0, len(data) & ~3, 4):
            w, = struct.unpack_from('<I', data, i)
            if w >> 26 == 3:
                out.add((va + i & 0xF0000000) | (w & 0x3FFFFFF) << 2)
    return out


def main():
    syms = read(sys.argv[2])
    if sys.argv[1] == 'dump':
        for addr, size, name in syms:
            print(f'{addr:08x}\t{size}\t{name}')
        return
    if sys.argv[1] == 'ghidra':
        for addr, size, name in syms:
            if size:
                print(name.replace(' ', '_'), f'0x{addr:x}', 'f')
        return
    called = jal_targets(load(sys.argv[3]))
    starts = {a for a, _s, _n in syms}
    lo, hi = min(starts), max(a + s for a, s, _n in syms)
    inside = {t for t in called if lo <= t < hi}
    print(f'{len(syms)} symbols, {lo:#x}..{hi:#x}')
    print(f'{len(inside)} call targets in that range, {len(inside & starts)} at a symbol start')


if __name__ == '__main__':
    main()
