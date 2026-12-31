#!/usr/bin/env python3
"""Readers for the GH3 (PS2) character formats: .skin, .ske, .ska. Layouts: docs/BAND.md.

Usage (from the repository root):  chars.py check     parse every file of expanded/, count bytes and report
"""
import collections
import glob
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def need(ok, what):
    if not ok:
        raise ValueError(what)


# ---------------------------------------------------------------- .skin

def vif(d, at):
    """(command, immediate, num, payload) for each VIF code of the DMA packet at `at`."""
    end = at + 16 + struct.unpack_from('<H', d, at)[0] * 16
    need(end <= len(d), 'DMA packet past the file')
    p = at + 8
    while p < end:
        imm, num, cmd = struct.unpack_from('<HBB', d, p)
        c, size = cmd & 0x7F, 0
        if c >= 0x60:
            size = ((32 >> (c & 3)) * ((c >> 2 & 3) + 1) * (num or 256) + 31) // 32 * 4
        elif c in (0x50, 0x51):
            size = (imm or 65536) * 16
        else:
            need(c in (0, 1, 2, 3, 0x10, 0x11, 0x13, 0x14, 0x15, 0x17), f'VIF code {cmd:#x} at {p:#x}')
        yield c, imm, num, d[p + 4:p + 4 + size]
        p += 4 + size


def rows(fmt, data, num):
    size = struct.calcsize(fmt)
    return [struct.unpack_from(fmt, data, size * i) for i in range(num or 256)]


def skin_groups(d, at):
    """One group per MSCNT: the vertex lists, positions, normals, uv and addresses, and the output tag."""
    g, per_vertex = {'lists': []}, False
    for c, imm, num, data in vif(d, at):
        if c == 1:                          # STCYCL: three quadwords per vertex, or one
            per_vertex = imm & 0xFF == 3
        elif c == 0x6E and per_vertex:      # V4-8 in the normal's place: a colour, for meshes that are not lit
            g['rgba'] = rows('<4B', data, num)
        elif c in (0x6E, 0x6A, 0x66):       # V4-8, V3-8, V2-8: lists by number of bones, matrix loads
            g['lists'] += rows({0x6E: '<4B', 0x6A: '<3B', 0x66: '<2B'}[c], data, num)
        elif c == 0x69:
            g['pos'] = rows('<3h', data, num)
        elif c == 0x7A:
            g['nrm'] = rows('<3b', data, num)
        elif c == 0x6D:
            g['uv' if per_vertex else 'tag'] = rows('<4H', data, num)
        elif c in (0x14, 0x15, 0x17):
            yield g
            g = {'lists': []}
    need(not g['lists'] and 'pos' not in g, 'vertices after the last MSCNT')


def signed16(x):
    """Texture coordinates are signed: a little below 0 is not 16."""
    return ((x + 0x8000) & 0xFFFF) - 0x8000


def skin_mesh(d, at, slots):
    """Vertices [(position, normal or None, uv, ((bone, weight of 32), ...), rgb or None)] and triangles of one mesh.

    `slots` maps a VU address of a skin matrix to the bone that was last loaded there.
    """
    verts, tris = [], []
    memory = {}     # VU address -> vertex left there by this or an earlier group (the output is double buffered)
    for g in skin_groups(d, at):
        need(all(k in g for k in ('pos', 'uv', 'tag')) and ('nrm' in g or 'rgba' in g), 'incomplete group')
        n = len(g['pos'])
        lists, used, total = g['lists'], 0, 0
        while total < 3 * n:
            total += lists[used][0]
            used += 1
        need(total == 3 * n, 'vertex lists do not add up')
        # After the vertex lists: a terminator, (slot, 1 + 3 * bone) loads, and another terminator.
        rest = lists[used:]
        need(len(rest) >= 2, 'no matrix load list')
        for slot, where, *_ in rest[1:-1]:
            need(where % 3 == 1, f'matrix address {where}')
            slots[slot] = where // 3
        first = len(verts)
        flat = [w for q in g['tag'] for w in q]
        pairs = [(flat[i], flat[i + 1]) for i in range(0, len(flat), 2)]
        heads = [(a & 0x7FFF, b) for a, b in pairs if a & 0x8000]
        need(len(heads) == 1, 'GIF tag')
        count, base = heads[0]
        out = [None] * count

        def put(word, vertex):
            index, over = divmod((word & 0x3FF) - base - 1, 3)
            need(over == 0 and 0 <= index < count, f'vertex address {word:#x} base {base:#x}')
            out[index] = (vertex, word >> 15)
            memory[word & 0x3FF] = vertex

        v = 0
        for entry in reversed(lists[:used]):       # the vertices run through the lists backwards
            bones = [slots[s] for s in entry[1:] if s]
            for _ in range(entry[0] // 3):
                u, t, d1, d2 = g['uv'][v]
                w1, w2 = d1 >> 10 & 31, d2 >> 10 & 31
                if len(bones) == 1:
                    need(w1 == w2 == 0, 'weights of a one-bone vertex')
                    weights = [32]
                elif len(bones) == 2:
                    need(w1 + w2 == 32, 'weights of a two-bone vertex')
                    weights = [w1, w2]
                else:
                    need(w1 >= w2 and w1 >= 32 - w1 - w2 > 0, 'weights of a three-bone vertex')
                    weights = [w1, w2, 32 - w1 - w2]
                skin = tuple(zip(bones, weights))
                normal = tuple(c / 127 for c in g['nrm'][v]) if 'nrm' in g else None
                colour = g['rgba'][v][:3] if 'rgba' in g else None
                verts.append((tuple(c / 4096 for c in g['pos'][v]), normal, (signed16(u) / 4096, signed16(t) / 4096), skin, colour))
                put(d2, first + v)              # the first address is stored last and wins
                put(d1, first + v)
                v += 1
        # Records (source, destination): a vertex that the strip needs a third time, or one that the group before
        # left in the other buffer.
        for src, dst in pairs:
            if not src & 0x8000 and (src or dst):
                need(src in memory, 'copy source')
                put(dst, memory[src])
        for i in range(2, count):
            if out[i] is not None and not out[i][1]:
                need(out[i - 1] is not None and out[i - 2] is not None, 'hole in a strip')
                tri = (out[i - 2][0], out[i - 1][0], out[i][0])
                if len(set(tri)) == 3:
                    tris.append(tri)
    return verts, tris


def read_skin_full(d):
    """[(texture QbKey, channel QbKey, vertices, triangles)] per mesh of a .skin file.

    The material record at 0x2C has its channel/pass key at +0x1C and its
    texture name key at +0x28. The .tex dictionary can hold several groups
    with the same texture name and different channels (guitars, basses,
    microphones, some peds); the channel selects the group.
    """
    one, meshes, materials = struct.unpack_from('<3I', d, 0)
    need(one == 1, 'skin version')
    material = {}
    for i in range(materials):
        o = 0x2C + 0x40 * i
        material[struct.unpack_from('<I', d, o)[0]] = (
            struct.unpack_from('<I', d, o + 0x1C)[0], struct.unpack_from('<I', d, o + 0x28)[0])
    out, slots = [], {}
    for i in range(meshes):
        key, at = struct.unpack_from('<2I', d, 0x30 + 0x40 * materials + 0x50 * i + 8)
        channel, texture = material[key]
        verts, tris = skin_mesh(d, at, slots)
        out.append((texture, channel, verts, tris))
    return out


def read_skin(d):
    """[(texture QbKey, vertices, triangles)] per mesh of a .skin file (channels dropped)."""
    return [(tex, verts, tris) for tex, _ch, verts, tris in read_skin_full(d)]


def skin_bytes(d):
    """Check that the parts of a .skin file follow each other without holes, and count its bytes by what is known."""
    one, meshes, materials, size = struct.unpack_from('<4I', d, 0)
    need(one == 1, 'skin version')
    table = 0x30 + 0x40 * materials
    need(struct.unpack_from('<I', d, table - 4)[0] == 0, 'gap before the mesh table')
    n = collections.Counter()
    n['header and tables: fields read'] = 16 + 8 * materials + 8 * meshes
    n['header and tables: not decoded'] = 28 + 56 * materials + 72 * meshes
    n['padding'] += 4
    end = table + 0x50 * meshes
    for i in range(meshes):
        at = struct.unpack_from('<I', d, table + 0x50 * i + 12)[0]
        need(at == end, 'hole before a mesh packet')
        end = at + 16 + 16 * struct.unpack_from('<H', d, at)[0]
        n['DMA tags and VIF codes'] += 8
        seen, per_vertex = 8, False
        for c, imm, num, data in vif(d, at):
            n['DMA tags and VIF codes'] += 4
            seen += 4 + len(data)
            if c == 1:
                per_vertex = imm & 0xFF == 3
            if c in (0x50, 0x51):
                n['GS registers: not decoded'] += len(data)
                continue
            if not data:
                continue
            count = num or 256
            used = count * ((32 >> (c & 3)) * ((c >> 2 & 3) + 1) // 8)
            n['padding'] += len(data) - used
            if c == 0x6E and per_vertex:
                n['vertex data'] += used
            elif c in (0x6E, 0x6A, 0x66):
                n['vertex and matrix lists'] += used
            elif c in (0x69, 0x7A, 0x6D):
                n['vertex data'] += used
            else:
                need(False, f'UNPACK {c:#x}')
        need(seen == end - at, 'VIF codes do not fill the packet')
    need(size == end and len(d) == end + 16 and not any(d[end:]), 'end of the file')
    n['padding'] += 16
    need(sum(n.values()) == len(d), 'byte count')
    return n


# ---------------------------------------------------------------- .ske

class Skeleton:
    def __init__(self, names, parents, translations, rotations):
        self.names, self.parents = names, parents           # QbKeys; indices, -1 for the root
        self.translations, self.rotations = translations, rotations     # neutral pose, relative to the parent
        self.inverse_bind = []      # per bone: 4x4 as 16 floats, rows first, the translation in 12..14
        self.flip_names, self.flip_indices = [], []         # the bone on the other side of the body, or 0 and -1
        self.flags = b''            # one byte per bone, meaning not decoded


def read_ske(d):
    """A .ske: a 0x30-byte header and eight tables, each straight after the one before."""
    head = struct.unpack_from('<12I', d, 0)
    magic, n = head[:2]
    need(magic == 0x300001 and head[2:4] == (0, 0), 'skeleton header')
    names_at, parents_at, flip_names_at, flips_at, flags_at, matrices_at, t_at, q_at = head[4:12]
    at = 0x30
    for offset, size in ((t_at, 16), (q_at, 16), (matrices_at, 64), (names_at, 4), (parents_at, 4),
                         (flip_names_at, 4), (flips_at, 4), (flags_at, 1)):
        need(offset == at, f'table at {offset:#x}, expected {at:#x}')
        at += size * n
    need(len(d) == align4(at) and not any(d[at:]), 'skeleton padding')
    names = list(struct.unpack_from(f'<{n}I', d, names_at))
    parents = [names.index(p) if p else -1 for p in struct.unpack_from(f'<{n}I', d, parents_at)]
    need(all(p < i for i, p in enumerate(parents)), 'bones are not in hierarchy order')
    translations = [struct.unpack_from('<4f', d, t_at + 16 * i) for i in range(n)]
    need(all(t[3] == 1 for t in translations), 'translation w')
    out = Skeleton(names, parents, [t[:3] for t in translations],
                   [struct.unpack_from('<4f', d, q_at + 16 * i) for i in range(n)])
    out.inverse_bind = [struct.unpack_from('<16f', d, matrices_at + 64 * i) for i in range(n)]
    out.flip_names = list(struct.unpack_from(f'<{n}I', d, flip_names_at))
    out.flip_indices = list(struct.unpack_from(f'<{n}i', d, flips_at))
    for i, name in zip(out.flip_indices, out.flip_names):
        need(name == (names[i] if i >= 0 else 0), 'flip tables disagree')
    out.flags = d[flags_at:at]
    return out


def matrix_error(skeleton):
    """Largest difference between the stored matrices and the inverse of the neutral pose."""
    worst = 0.0
    for m, (q, t) in zip(skeleton.inverse_bind, pose(skeleton)):
        back = conj(q)
        rows_ = [rot(back, axis) for axis in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]
        move = rot(back, (-t[0], -t[1], -t[2]))
        worst = max([worst] + [abs(m[4 * i + j] - rows_[i][j]) for i in range(3) for j in range(3)]
                    + [abs(m[12 + j] - move[j]) for j in range(3)])
    return worst


# ---------------------------------------------------------------- .ska

class Anim:
    def __init__(self):
        self.flags = self.duration = 0
        self.bones = 0
        self.animated = []      # per bone: is it in the clip's bone mask
        self.rotations = []     # per bone: [(frame of 1/60 s, (x, y, z, w))]
        self.translations = []  # per bone: [(frame, (x, y, z))]
        self.custom = []        # (word, type, payload)

    @property
    def difference(self):
        """A clip to lay over another one (the `_d` clips; guitar_anim_tree.q: applydifference). Flag 0x200."""
        return bool(self.flags & 0x200)

    @property
    def relative(self):
        """Translation keys are added to the skeleton's neutral translation, not put in its place
        (GetCompressedInterpolatedFrames 0x1255e8: flags 0x4000 and 0x20000)."""
        return self.flags & 0x24000 == 0x24000


def standard_keys(root='expanded/anims'):
    """The two tables that one-byte indices point into (guitar.q: InitAnimCompressTable)."""
    out = []
    for name in ('standardkeyq.bin', 'standardkeyt.bin'):
        d = open(os.path.join(root, name), 'rb').read()
        need(len(d) == 2048, name)
        out.append([struct.unpack_from('<4h', d, 8 * i) for i in range(256)])
    return out


def quat(x, y, z):
    """w is not stored: GetInterpolatedFrames takes the root of 1 - x2 - y2 - z2, clamped at 0."""
    if x == y == z == 0:
        return (0.0, 0.0, 0.0, 1.0)
    x, y, z = x / 32768, y / 32768, z / 32768
    return (x, y, z, max(0.0, 1 - x * x - y * y - z * z) ** 0.5)


def rotation_keys(d, at, end, flags, table):
    keys = []
    while at < end:
        if flags & 0x100:                   # 16-bit time of its own, then the flag word
            time, word = struct.unpack_from('<2H', d, at)
            at += 4
        else:
            word = struct.unpack_from('<H', d, at)[0]
            time = word
            at += 2
        if not word & 0x4000:               # three whole components
            xyz = struct.unpack_from('<3h', d, at)
            at += 6
            packed_time = word
        elif not word & 0x3800:             # one byte: all three from the table
            xyz = table[d[at]][:3]
            at += 1
            packed_time = word & 0x7FF
        else:                               # per component: one byte or two
            xyz = []
            for bit in (0x2000, 0x1000, 0x800):
                if word & bit:
                    xyz.append(table[d[at]][3] if flags & 0x10000 else d[at])
                    at += 1
                else:
                    xyz.append(struct.unpack_from('<h', d, at)[0])
                    at += 2
            packed_time = word & 0x7FF
        keys.append(((time if flags & 0x100 else packed_time) & 0x7FFF, quat(*xyz)))
    need(at == end, 'rotation keys run over')
    return keys


def translation_keys(d, at, end, table):
    keys = []
    while at < end:
        head = d[at]
        if head & 0x40:
            time = head & 0x3F
            at += 1
        else:
            time = struct.unpack_from('<H', d, at + 1)[0]
            at += 3
        if head & 0x80:
            xyz = table[d[at]][:3]
            at += 1
        else:
            xyz = struct.unpack_from('<3h', d, at)
            at += 6
        keys.append((time, tuple(c / 256 for c in xyz)))
    need(at == end, 'translation keys run over')
    return keys


def align4(n):
    return n + 3 & ~3


def read_ska(d, tables):
    a = Anim()
    version, a.flags, a.duration, zero, n, nq, nt, custom = struct.unpack_from('<IIfBBHHH', d, 0)
    need(version == 0x28 and zero == 0, 'animation version')
    need(d[0x14:0x28] == b'\xff' * 20, 'pointers')
    # Only the compressed stream occurs: flag 0x800000, not 0x10000000, and never 0x8000000 (hires).
    need(a.flags & 0x800000 and not a.flags & 0x18000000, f'stream kind {a.flags:#x}')
    a.bones = n
    qbytes, tbytes = struct.unpack_from('<2I', d, 0x28)
    qsizes = struct.unpack_from(f'<{n}H', d, 0x30)
    at = 0x30 + 2 * n
    if struct.unpack_from('<H', d, at)[0] == 0xFFFF:
        tsizes, at = (0,) * n, at + 2
    else:
        tsizes, at = struct.unpack_from(f'<{n}H', d, at), at + 2 * n
    at = align4(at)
    a.animated = [True] * n
    if a.flags & 0x80000:                   # bone mask of a partial animation
        count = struct.unpack_from('<I', d, at)[0]
        words = struct.unpack_from(f'<{(max(count - 1, 0) >> 5) + 1}I', d, at + 4)
        need(count >= n, 'bone mask')
        a.animated = [bool(words[i >> 5] >> (i & 31) & 1) for i in range(n)]
        at = align4(at + 4 + 4 * len(words))
    need(sum(qsizes) == qbytes and sum(tsizes) == tbytes, 'key block sizes')
    qat, tat = at, at + qbytes
    for i in range(n):
        a.rotations.append(rotation_keys(d, qat, qat + qsizes[i], a.flags, tables[0]))
        a.translations.append(translation_keys(d, tat, tat + tsizes[i], tables[1]))
        qat, tat = qat + qsizes[i], tat + tsizes[i]
    need(sum(map(len, a.rotations)) == nq and sum(map(len, a.translations)) == nt, 'key counts')
    at = tat
    if custom:
        at = align4(at)
        for _ in range(custom):
            word, kind, size = struct.unpack_from('<3I', d, at)
            a.custom.append((word, kind, d[at + 12:at + 12 + size]))
            at += 12 + size
    need(at <= len(d) and len(d) - at < 16 and not any(d[at:]), f'{len(d) - at} bytes left')
    a.padding = len(d) - at
    return a


# ---------------------------------------------------------------- maths

def qmul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)


def conj(q):
    return (-q[0], -q[1], -q[2], q[3])


def rot(q, v):
    return qmul(qmul(q, (v[0], v[1], v[2], 0.0)), conj(q))[:3]


def add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def pose(skeleton, rotations=None, translations=None):
    """World (rotation, position) of every bone. Stored quaternions turn the other way round: conjugate."""
    rotations = rotations or skeleton.rotations
    translations = translations or skeleton.translations
    world = []
    for i, parent in enumerate(skeleton.parents):
        q = conj(rotations[i])
        if parent < 0:
            world.append((q, translations[i]))
        else:
            pq, pt = world[parent]
            world.append((qmul(pq, q), add(pt, rot(pq, translations[i]))))
    return world


def sample(keys, frame):
    """The two keys around `frame` and the fraction between them; the last key is held."""
    for (t0, a), (t1, b) in zip(keys, keys[1:]):
        if t0 <= frame <= t1:
            return a, b, (frame - t0) / (t1 - t0) if t1 > t0 else 0.0
    return keys[-1][1], keys[-1][1], 0.0


def local_pose(skeleton, anim, seconds):
    """(rotations, translations) of a full clip at a time, for pose(). Bones without keys stay neutral.

    Difference clips are not handled: the order in which the engine multiplies them on is not decoded.

    The interpolation is a normalized lerp on the shorter arc: a guess, the VU code is not decoded.
    """
    need(not anim.difference, 'a difference clip')
    rotations, translations = list(skeleton.rotations), list(skeleton.translations)
    frame = seconds * 60
    for i in range(min(anim.bones, len(rotations))):
        if not anim.animated[i]:
            continue
        if anim.rotations[i]:
            a, b, f = sample(anim.rotations[i], frame)
            if sum(x * y for x, y in zip(a, b)) < 0:
                b = tuple(-x for x in b)
            q = [x + (y - x) * f for x, y in zip(a, b)]
            n = sum(x * x for x in q) ** 0.5
            rotations[i] = tuple(x / n for x in q)
        if anim.translations[i]:
            a, b, f = sample(anim.translations[i], frame)
            t = tuple(x + (y - x) * f for x, y in zip(a, b))
            translations[i] = add(skeleton.translations[i], t) if anim.relative else t
    return rotations, translations


def skin_points(verts, bind, world):
    """Vertex positions of a pose: each bone moves the vertex from the bind pose, blended by weight."""
    delta = []
    for (bq, bt), (wq, wt) in zip(bind, world):
        q = qmul(wq, conj(bq))
        delta.append((q, sub(wt, rot(q, bt))))
    out = []
    for p, _n, _uv, skin, _c in verts:
        x = y = z = 0.0
        for bone, weight in skin:
            q, t = delta[bone]
            r = rot(q, p)
            w = weight / 32
            x, y, z = x + (r[0] + t[0]) * w, y + (r[1] + t[1]) * w, z + (r[2] + t[2]) * w
        out.append((x, y, z))
    return out


# ---------------------------------------------------------------- check

def check():
    total, counted, matrix = collections.Counter(), collections.Counter(), 0.0
    for path in sorted(glob.glob('expanded/models/**/*.skin.ps2', recursive=True)):
        try:
            data = open(path, 'rb').read()
            meshes = read_skin(data)
            known = skin_bytes(data)
        except (ValueError, KeyError, IndexError, struct.error) as e:
            total['skin failed'] += 1
            if total['skin failed'] < 30:
                print(f'FAIL {path}: {e!r}')
            continue
        total['skin'] += 1
        counted.update(known)
        for _tex, v, t in meshes:
            total['vertices'] += len(v)
            total['triangles'] += len(t)
    for path in sorted(glob.glob('expanded/skeletons/*.ske.ps2')):
        skeleton = read_ske(open(path, 'rb').read())
        matrix = max(matrix, matrix_error(skeleton))
        total['ske'] += 1
        total['bones'] += len(skeleton.names)
    tables = standard_keys()
    for path in sorted(glob.glob('expanded/**/*.ska.ps2', recursive=True)):
        try:
            a = read_ska(open(path, 'rb').read(), tables)
        except (ValueError, IndexError, struct.error) as e:
            total['ska failed'] += 1
            if total['ska failed'] < 20:
                print(f'FAIL {path}: {e}')
            continue
        total['ska'] += 1
        total['rotation keys'] += sum(map(len, a.rotations))
        total['translation keys'] += sum(map(len, a.translations))
        total['custom keys'] += len(a.custom)
        total['ska padding bytes'] += a.padding
        for kind in a.custom:
            total[f'custom type {kind[1]} size {len(kind[2])}'] += 1
    print(dict(total))
    print('skin bytes:', ', '.join(f'{k} {v}' for k, v in counted.most_common()), f'| all {sum(counted.values())}')
    print(f'ske: inverse bind matrices differ from the neutral pose by at most {matrix:.6f}')


if __name__ == '__main__':
    need(sys.argv[1:] == ['check'], __doc__)
    check()
