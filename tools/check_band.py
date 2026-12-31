#!/usr/bin/env python3
"""Validate the generated band.bin character/role sections (docs/BAND.md).

Usage: check_band.py [BAND_BIN]   default port/assets/band.bin
Checks the main GH3B blob, the GH3D store section pointer and every GH3R role
blob (header counts, bone/vertex/triangle/texture/clip ranges, finite fields).
"""
import math
import os
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def check_blob(d, base, length, label):
    need(base + length <= len(d) and length >= 64, f'{label}: blob range')
    magic, ver, bones, meshes, textures, clips, iks, bones_at, meshes_at, tex_at, clips_at, ik_at, total = \
        struct.unpack_from('<4s12I', d, base)
    need(magic == b'GH3B' and ver == 1, f'{label}: header')
    need(total == length, f'{label}: length {total} != {length}')
    for off, size, count, name in ((bones_at, 36, bones, 'bones'), (meshes_at, 20, meshes, 'meshes'),
                                   (tex_at, 16, textures, 'textures'), (clips_at, 32, clips, 'clips'),
                                   (ik_at, 28, iks, 'ik')):
        need(base + bones_at <= base + off and base + off + size * count <= base + length, f'{label}: {name} range')
    for i in range(bones):
        o = base + bones_at + 36 * i
        name, parent = struct.unpack_from('<Ii', d, o)
        t = struct.unpack_from('<3f', d, o + 8)
        q = struct.unpack_from('<4f', d, o + 20)
        need(name != 0 and -1 <= parent < i and all(math.isfinite(x) for x in t + q), f'{label}: bone {i}')
        need(abs(sum(x * x for x in q) - 1.0) < 0.01, f'{label}: bone {i} quat')
    for i in range(meshes):
        o = base + meshes_at + 20 * i
        ti, vat, vn, tat, tn = struct.unpack_from('<5I', d, o)
        vat += base
        tat += base
        need(ti < textures and vn > 0 and tn > 0, f'{label}: mesh {i}')
        lo, hi = base, base + length
        need(lo <= vat and vat + vn * 32 <= hi and lo <= tat and tat + tn * 6 <= hi, f'{label}: mesh {i} range')
        for k in range(vn):
            v = vat + 32 * k
            pos = struct.unpack_from('<3f2f', d, v)
            need(all(math.isfinite(x) for x in pos), f'{label}: vertex {i}/{k}')
            need(max(d[v + 24:v + 28]) < bones, f'{label}: vertex {i}/{k} bone index')
            need(sum(d[v + 28:v + 32]) in (0, 32), f'{label}: vertex {i}/{k} weights')
        for k in range(tn):
            a, b, c = struct.unpack_from('<3H', d, tat + 6 * k)
            need(a < vn and b < vn and c < vn, f'{label}: triangle {i}/{k}')
    for i in range(textures):
        o = base + tex_at + 16 * i
        name, w, h, at, _ = struct.unpack_from('<IHHII', d, o)
        at += base
        need(w > 0 and h > 0 and base <= at and at + w * h * 4 <= base + length, f'{label}: texture {i}')
    for i in range(clips):
        o = base + clips_at + 32 * i
        name, kind, dur, flags, tracks, tr_at, z0, z1 = struct.unpack_from('<IIf5I', d, o)
        tr_at += base
        need(name != 0 and kind <= 5 and math.isfinite(dur) and dur >= 0 and tracks <= bones, f'{label}: clip {i}')
        need(base <= tr_at and tr_at + tracks * 16 <= base + length, f'{label}: clip {i} tracks')
        for t in range(tracks):
            to = tr_at + 16 * t
            bone, _, rn, tn, ra, ta_ = struct.unpack_from('<4H2I', d, to)
            ra += base
            ta_ += base
            need(bone < bones, f'{label}: track bone')
            need(base <= ra and ra + rn * 8 <= base + length, f'{label}: rotation keys')
            need(base <= ta_ and ta_ + tn * 8 <= base + length, f'{label}: translation keys')
    for i in range(iks):
        o = base + ik_at + 28 * i
        b0, b1, b2, bt = struct.unpack_from('<4H', d, o)
        fr = struct.unpack_from('<5f', d, o + 8)
        need(max(b0, b1, b2, bt) < bones and all(math.isfinite(x) for x in fr), f'{label}: ik {i}')
    return {'bones': bones, 'meshes': meshes, 'textures': textures, 'clips': clips, 'ik': iks}


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'port/assets/band.bin')
    d = open(path, 'rb').read()
    info = check_blob(d, 0, struct.unpack_from('<I', d, 48)[0], 'main')
    store_at, store_len = struct.unpack_from('<2I', d, 52)
    need(d[store_at:store_at + 4] == b'GH3D' and store_at + store_len <= len(d), 'store section')
    roles_at = struct.unpack_from('<I', d, 60)[0]
    need(d[roles_at:roles_at + 4] == b'GH3R', 'GH3R magic')
    ver, count = struct.unpack_from('<2I', d, roles_at + 4)
    need(ver == 1, 'GH3R version')
    seen = set()
    roles = {}
    for i in range(count):
        role, name, at, length, bones, clips = struct.unpack_from('<6I', d, roles_at + 16 + 24 * i)
        label = f'role {role}'
        need(role not in seen and name != 0, f'{label}: duplicate/name')
        seen.add(role)
        r = check_blob(d, at, length, label)
        need(r['bones'] == bones and r['clips'] == clips, f'{label}: table mismatch')
        roles[role] = r
    print(f'check_band: main {info["bones"]} bones/{info["clips"]} clips, store {store_len} bytes, '
          f'{count} roles ({sum(r["textures"] for r in roles.values())} textures, '
          f'{sum(r["meshes"] for r in roles.values())} meshes, {sum(r["clips"] for r in roles.values())} clips): OK')


if __name__ == '__main__':
    main()
