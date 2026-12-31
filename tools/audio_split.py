#!/usr/bin/env python3
"""Split GH3 PS2 streams into one .vag per channel (ffmpeg decodes those).

.IMF / .ISF: channels interleaved in 128 KiB blocks; the first block of every
channel starts with a 64-byte "MSVp" header (big endian: size at 12, rate at 16,
name at 32). .MSV: the same, one channel. SOUNDS/SFX.WAD: plain VAGp files, one
after the other.

Usage: audio_split.py FILE OUTDIR
"""
import os
import re
import struct
import sys

BLOCK = 0x20000


def channels(d):
    n = 1
    while d[n * BLOCK:n * BLOCK + 4] == b'MSVp':
        n += 1
    if n == 1:
        return [d]
    return [b''.join(d[i:i + BLOCK] for i in range(c * BLOCK, len(d), n * BLOCK)) for c in range(n)]


def sounds(d):
    p = d.find(b'VAGp')
    while p >= 0:
        size, = struct.unpack_from('>I', d, p + 12)
        yield d[p:p + 64 + size]
        p = d.find(b'VAGp', p + 64)


def main():
    path, out = sys.argv[1:3]
    os.makedirs(out, exist_ok=True)
    d = open(path, 'rb').read()
    base = os.path.basename(path).split('.')[0]
    parts = list(sounds(d)) if d[:4] == b'VAGp' else channels(d)
    for i, v in enumerate(parts):
        size, rate = struct.unpack_from('>II', v, 12)
        name = re.sub(r'[^A-Za-z0-9_-]', '_', v[32:48].split(b'\0')[0].decode('latin1'))
        with open(os.path.join(out, f'{base}_{i:03d}_{name}.vag'), 'wb') as f:
            f.write(b'VAGp' + v[4:64 + size])
        if len(parts) < 10:
            print(f'{i}: {name} {rate} Hz {size // 16 * 28 / rate:.1f} s')
    print(f'{len(parts)} files')


if __name__ == '__main__':
    main()
